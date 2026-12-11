"""Read, validate and import the three processed CSV files (T3.03, T3.04).

Validation rules are documented in docs/DATA_SCHEMA.md, section "Validation import".
Derived columns are checked with the repo's own normalization (R1); never rewritten here.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from src.utils.data_utils import batch_key, iso_date, name_key

from .columns import CSV_COLUMNS, GROUP_FILES, VALID_SCOPES
from .models import DatasetState, ImportRun, Product, RecallNotice, RecallRecord

ERROR_CODES = ('duplicate', 'identity_error', 'scope_error', 'source_error',
               'batch_error', 'date_error', 'derived_error')
DATE_COLUMNS = ('manufacture_date', 'expiry_date', 'notice_date')


class FatalImportError(Exception):
    """Whole import must be rejected (missing file or column, unreadable CSV, DB error)."""


@dataclass
class RowError:
    file: str
    line: int
    record_id: str
    code: str
    message: str

    def as_dict(self):
        return self.__dict__.copy()


@dataclass
class ImportPlan:
    data_dir: Path
    rows: dict = field(default_factory=lambda: {g: [] for g, _ in GROUP_FILES})  # group -> valid rows
    line_numbers: dict = field(default_factory=dict)  # (group, record_id) -> 1-based CSV line
    counts: dict = field(default_factory=dict)  # file -> {read, valid, <error codes>}
    errors: list = field(default_factory=list)

    @property
    def valid_rows(self):
        return [(g, r) for g, _ in GROUP_FILES for r in self.rows[g]]

    def snapshot_label(self) -> str:
        dates = [r['retrieved_at'] for _, r in self.valid_rows if iso_date(r['retrieved_at'])]
        return max(dates) if dates else ''


def resolve_data_dir(value) -> Path:
    path = Path(value) if value else Path(settings.RECALLLENS_DATA_DIR)
    if not path.is_absolute() and not path.exists():
        path = Path(settings.REPO_ROOT) / path
    return path.resolve()


def read_group_file(path: Path) -> list[dict]:
    """Read one CSV as strings only (AGENTS rule 4). Raises FatalImportError."""
    if not path.is_file():
        raise FatalImportError(f'Thiếu tệp {path.name} trong {path.parent}')
    try:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding='utf-8-sig')
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        raise FatalImportError(f'Không đọc được {path.name}: {exc}') from exc
    header = list(frame.columns)
    missing = [c for c in CSV_COLUMNS if c not in header]
    extra = [c for c in header if c not in CSV_COLUMNS]
    if missing or extra:
        raise FatalImportError(f'{path.name}: header không khớp 62 cột hợp đồng; thiếu {missing}, thừa {extra}')
    return [{c: str(row[c]) for c in CSV_COLUMNS} for row in frame.to_dict('records')]


def derived_mismatches(row: dict) -> list[str]:
    """Columns whose stored derived value differs from the repo normalization (R1)."""
    expected = {
        'product_key': name_key(row['product_name']),
        'batch_key': batch_key(row['batch_number']),
        'batch_candidate_key': batch_key(row['batch_number']).upper(),
        'manufacturer_key': name_key(row['manufacturer']),
        'package_key': name_key(row['package_size']),
    }
    for col in DATE_COLUMNS:
        expected[f'{col}_norm'] = iso_date(row[col])
    return [c for c, v in expected.items() if row[c] != v]


def validate_row(group: str, row: dict) -> tuple[str, str] | None:
    """Return (error_code, message) for a soft error, or None if the row is valid.

    Missing batch is an error only for clean rows with SPECIFIC_BATCH scope (contract 5.1).
    """
    if not row['record_id'].strip() or not row['recall_id'].strip() or not row['product_name'].strip():
        return 'identity_error', 'Thiếu record_id, recall_id hoặc product_name'
    scope = row['recall_scope']
    if scope not in VALID_SCOPES:
        return 'scope_error', f'recall_scope không hợp lệ: {scope!r}'
    if group == 'clean' and scope != 'SPECIFIC_BATCH':
        return 'scope_error', 'Nhóm clean chỉ nhận SPECIFIC_BATCH'
    if group == 'supplement' and scope == 'SPECIFIC_BATCH':
        return 'scope_error', 'Nhóm supplement chỉ nhận ALL_BATCHES hoặc CONDITIONAL'
    url = row['source_url'].strip()
    parsed_url = urlparse(url)
    if parsed_url.scheme not in ('http', 'https') or not parsed_url.netloc:
        return 'source_error', 'Thiếu nguồn văn bản (source_url) hoặc URL không hợp lệ'
    if group == 'clean' and scope == 'SPECIFIC_BATCH' and not row['batch_number'].strip():
        return 'batch_error', 'Dòng clean SPECIFIC_BATCH thiếu mã lô'
    bad_dates = [c for c in DATE_COLUMNS if row[c].strip() and not iso_date(row[c])]
    if bad_dates:
        return 'date_error', f'Ngày không hợp lệ (cần YYYY-MM-DD): {", ".join(bad_dates)}'
    mismatched = derived_mismatches(row)
    if mismatched:
        return 'derived_error', f'Cột dẫn xuất không khớp chuẩn hóa của repo: {", ".join(mismatched)}'
    return None


def build_plan(data_dir) -> ImportPlan:
    """Read the three files and classify every row. No DB access."""
    plan = ImportPlan(resolve_data_dir(data_dir))
    loaded = [(g, name, read_group_file(plan.data_dir / name)) for g, name in GROUP_FILES]

    # Duplicate source ids, within and across files. Identical copies: keep the first.
    # Conflicting copies: reject every occurrence (we cannot know which one is right).
    occurrences: dict[str, list] = {}
    for group, name, rows in loaded:
        for idx, row in enumerate(rows):
            rid = row['record_id'].strip()
            if rid:
                occurrences.setdefault(rid, []).append((group, name, idx, row))
    duplicate_at = {}
    for rid, occ in occurrences.items():
        if len(occ) == 1:
            continue
        identical = all(o[0] == occ[0][0] and o[3] == occ[0][3] for o in occ)
        rejected = occ[1:] if identical else occ
        for group, name, idx, _ in rejected:
            duplicate_at[(name, idx)] = (
                'Trùng record_id (bản sao giống hệt, giữ dòng đầu)' if identical
                else 'Trùng record_id với nội dung khác nhau; bỏ mọi dòng trùng')

    for group, name, rows in loaded:
        counts = {'read': len(rows), 'valid': 0, **{c: 0 for c in ERROR_CODES}}
        for idx, row in enumerate(rows):
            problem = (('duplicate', duplicate_at[(name, idx)]) if (name, idx) in duplicate_at
                       else validate_row(group, row))
            if problem:
                counts[problem[0]] += 1
                plan.errors.append(RowError(name, idx + 2, row['record_id'], *problem))
            else:
                counts['valid'] += 1
                plan.rows[group].append(row)
                plan.line_numbers[(group, row['record_id'])] = idx + 2
        plan.counts[name] = counts
    return plan


def diff_against_db(plan: ImportPlan) -> dict:
    """Read-only preview: how many rows would be created, updated, unchanged or skipped."""
    existing = {r.record_id: r for r in RecallRecord.objects.filter(
        record_id__in=[r['record_id'] for _, r in plan.valid_rows])}
    out = {'created': 0, 'updated': 0, 'unchanged': 0, 'group_conflict': 0}
    for group, row in plan.valid_rows:
        rec = existing.get(row['record_id'])
        if rec is None:
            out['created'] += 1
        elif rec.source_group != group:
            out['group_conflict'] += 1
        elif any(getattr(rec, c) != row[c] for c in CSV_COLUMNS):
            out['updated'] += 1
        else:
            out['unchanged'] += 1
    return out


def backup_database(backup_dir=None) -> Path:
    """Copy the live SQLite DB with the online backup API and verify integrity."""
    target_dir = Path(backup_dir or settings.RECALLLENS_BACKUP_DIR)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f'db-{datetime.now():%Y%m%d-%H%M%S-%f}.sqlite3'
    connection.ensure_connection()
    dest = sqlite3.connect(target)
    try:
        connection.connection.backup(dest)
        if dest.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise FatalImportError('Bản sao lưu không qua integrity_check')
    except Exception:
        dest.close()
        target.unlink(missing_ok=True)
        raise
    dest.close()
    return target


def record_failed_import(data_dir, message: str, *, started_at=None, counts=None,
                         errors=None, backup_path: str = '') -> ImportRun:
    """Persist a failed ImportRun without changing DatasetState.version (DATA_SCHEMA.md 4.1)."""
    before = DatasetState.current()
    version_now = before.version if before else 0
    return ImportRun.objects.create(
        started_at=started_at or timezone.now(),
        data_dir=str(resolve_data_dir(data_dir)),
        status=ImportRun.STATUS_FAILED,
        counts=counts or {},
        errors=list(errors or []) + [{'code': 'fatal', 'message': message}],
        version_before=version_now,
        version_after=version_now,
        backup_path=backup_path,
    )


def _upsert_product(row: dict) -> Product:
    keys = {k: row[k] for k in ('product_key', 'manufacturer_key', 'package_key')}
    values = {k: row[k] for k in ('product_name', 'brand', 'product_category', 'manufacturer', 'package_size')}
    product, _ = Product.objects.update_or_create(**keys, defaults=values)
    return product


def _upsert_notice(row: dict) -> RecallNotice:
    values = {k: row[k] for k in ('document_number', 'issuing_authority', 'notice_date', 'recall_type', 'source_url')}
    notice, _ = RecallNotice.objects.update_or_create(recall_id=row['recall_id'], defaults=values)
    return notice


def apply_plan(plan: ImportPlan, *, backup: bool = False, actor=None, actor_label: str = 'cli',
               reason: str = '', source_label: str = '') -> ImportRun:
    """Write the plan in one transaction. Fatal errors roll back everything and log a failed ImportRun.

    A successful run also writes one `AuditEntry(action='import')` in the same transaction (ADM-19).
    `source_label` replaces the temp folder path in `ImportRun.data_dir` for web uploads.
    """
    from .audit import log_change  # local import: audit imports models only, avoids a cycle
    started = timezone.now()
    before = DatasetState.current()
    version_before = before.version if before else 0
    totals = {'created': 0, 'updated': 0, 'unchanged': 0, 'group_conflict': 0}
    errors = [e.as_dict() for e in plan.errors]
    backup_path = ''
    try:
        if backup:
            backup_path = str(backup_database())
        with transaction.atomic():
            existing = {r.record_id: r for r in RecallRecord.objects.select_for_update().filter(
                record_id__in=[r['record_id'] for _, r in plan.valid_rows])}
            for group, row in plan.valid_rows:
                rec = existing.get(row['record_id'])
                if rec is not None and rec.source_group != group:
                    # Never move a record between groups on import (contract 5.1); Admin decides.
                    totals['group_conflict'] += 1
                    errors.append({'file': dict(GROUP_FILES)[group],
                                   'line': plan.line_numbers.get((group, row['record_id']), 0),
                                   'record_id': row['record_id'],
                                   'code': 'group_conflict',
                                   'message': f'Đang ở nhóm {rec.source_group} trong DB; giữ nguyên, cần Admin xử lý'})
                    continue
                if rec is not None and all(getattr(rec, c) == row[c] for c in CSV_COLUMNS):
                    totals['unchanged'] += 1
                    continue
                product, notice = _upsert_product(row), _upsert_notice(row)
                if rec is None:
                    rec = RecallRecord(
                        source_group=group,
                        review_status=(RecallRecord.REVIEW_NEEDED if group == RecallRecord.GROUP_REVIEW
                                       else RecallRecord.REVIEW_NOT_REQUIRED))
                    totals['created'] += 1
                else:
                    rec.version += 1  # keeps admin state: is_active, review_status
                    totals['updated'] += 1
                rec.product, rec.notice = product, notice
                for c in CSV_COLUMNS:
                    setattr(rec, c, row[c])
                rec.save()
            changed = totals['created'] + totals['updated'] > 0
            state = DatasetState.bump(plan.snapshot_label()) if changed else DatasetState.current()
            version_after = state.version if state else 0
            run = ImportRun.objects.create(
                started_at=started, data_dir=source_label or str(plan.data_dir),
                status=ImportRun.STATUS_SUCCESS,
                counts={'files': plan.counts, 'totals': totals}, errors=errors,
                version_before=version_before, version_after=version_after, backup_path=backup_path)
            log_change(actor, 'import', run, reason=reason, actor_username=actor_label,
                       after={'import_run': run.pk, 'totals': totals,
                              'version_before': version_before, 'version_after': version_after,
                              'backup_path': backup_path, 'data_dir': run.data_dir})
        return run
    except Exception as exc:
        record_failed_import(
            plan.data_dir, str(exc), started_at=started,
            counts={'files': plan.counts}, errors=errors, backup_path=backup_path)
        raise FatalImportError(f'Import thất bại, đã rollback toàn bộ: {exc}') from exc
