"""Domain helpers for controlled Admin edits and review-to-clean approval (T3.05).

Derived columns are recomputed exclusively with the repository's normalization
functions in `src/utils/data_utils.py` (contract v0.2, R1).
"""
from __future__ import annotations

from urllib.parse import urlparse

from src.utils.data_utils import batch_key, iso_date, name_key

from .columns import CSV_COLUMNS, VALID_SCOPES
from .importer import DATE_COLUMNS, _upsert_notice, _upsert_product
from .models import RecallRecord


def recompute_derived_fields(record: RecallRecord) -> None:
    """Recompute derived `*_key`, `*_norm`, and related flags in-place using repo logic (R1)."""
    record.product_key = name_key(record.product_name)
    record.batch_key = batch_key(record.batch_number)
    record.batch_candidate_key = record.batch_key.upper()
    record.manufacturer_key = name_key(record.manufacturer)
    record.package_key = name_key(record.package_size)

    for col in DATE_COLUMNS:
        raw = getattr(record, col)
        norm = iso_date(raw)
        setattr(record, f'{col}_norm', norm)
        state = 'MISSING' if not raw.strip() else ('AVAILABLE' if norm else 'INVALID')
        setattr(record, f'{col}_date_state' if not col.endswith('_date') else f'{col}_state', state)

    record.notice_month_norm = (
        record.notice_date_norm[:7] if record.notice_date_norm else record.notice_month.strip()[:7]
    )
    record.batch_length = str(len(record.batch_key))
    s = record.batch_key
    record.batch_pattern = (
        'MISSING' if not s
        else 'DIGITS' if s.isascii() and s.isdigit()
        else 'LETTERS' if s.isalpha()
        else 'ALPHANUMERIC' if s.isalnum()
        else 'WITH_SEPARATOR_OR_OTHER'
    )
    record.leading_zero = str(record.batch_key.startswith('0'))
    mfg, exp = record.manufacture_date_norm, record.expiry_date_norm
    record.date_order_issue = (
        ('MFG_AFTER_EXPIRY' if mfg > exp else 'MFG_EQUALS_EXPIRY' if mfg == exp else '')
        if mfg and exp else ''
    )
    record.mfg_after_notice = str(bool(
        mfg and record.notice_date_norm and mfg > record.notice_date_norm
    ))
    record.matching_eligible_clean = str(record.source_group == RecallRecord.GROUP_CLEAN)


def validate_record_business_rules(record: RecallRecord, *, target_group: str | None = None) -> list[str]:
    """Validate core business rules for a RecallRecord (used by Admin form and clean approval)."""
    group = target_group or record.source_group
    errors: list[str] = []
    if not record.record_id.strip():
        errors.append('Thiếu record_id.')
    if not record.recall_id.strip():
        errors.append('Thiếu recall_id.')
    if not record.product_name.strip():
        errors.append('Thiếu tên sản phẩm (product_name).')

    scope = record.recall_scope
    if scope not in VALID_SCOPES:
        errors.append(f'recall_scope không hợp lệ: {scope!r}.')
    elif group == RecallRecord.GROUP_CLEAN and scope != 'SPECIFIC_BATCH':
        errors.append('Nhóm clean chỉ nhận recall_scope=SPECIFIC_BATCH.')
    elif group == RecallRecord.GROUP_SUPPLEMENT and scope == 'SPECIFIC_BATCH':
        errors.append('Nhóm supplement chỉ nhận ALL_BATCHES hoặc CONDITIONAL.')

    url = record.source_url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ('http', 'https') or not parsed.netloc:
        errors.append('source_url phải là URL http:// hoặc https:// hợp lệ.')

    if group == RecallRecord.GROUP_CLEAN and scope == 'SPECIFIC_BATCH' and not record.batch_number.strip():
        errors.append('Hồ sơ clean (SPECIFIC_BATCH) bắt buộc có mã lô (batch_number).')

    for col in DATE_COLUMNS:
        raw = getattr(record, col).strip()
        if raw and not iso_date(raw):
            errors.append(f'{col} không đúng định dạng ISO YYYY-MM-DD: {raw!r}.')

    mfg = iso_date(record.manufacture_date)
    exp = iso_date(record.expiry_date)
    if mfg and exp and mfg > exp:
        errors.append('Ngày sản xuất (manufacture_date) không được sau hạn sử dụng (expiry_date).')
    return errors


def validate_for_clean_approval(record: RecallRecord) -> list[str]:
    """Business-rule checklist required before moving a review record into clean (T3.05)."""
    errors: list[str] = []
    if record.source_group != RecallRecord.GROUP_REVIEW:
        errors.append(f'Hồ sơ đang ở nhóm {record.source_group}, không thuộc nhóm review.')
    if record.review_status == RecallRecord.REVIEW_REJECTED:
        errors.append('Hồ sơ đã bị từ chối (rejected), không thể duyệt đưa vào clean.')
    errors.extend(validate_record_business_rules(record, target_group=RecallRecord.GROUP_CLEAN))
    return errors


def sync_record_relations(record: RecallRecord) -> None:
    """Ensure `record.product` and `record.notice` reflect the record's CSV fields."""
    row = {col: getattr(record, col) for col in CSV_COLUMNS}
    record.product = _upsert_product(row)
    record.notice = _upsert_notice(row)


def approve_review_record(record: RecallRecord) -> tuple[bool, list[str]]:
    """Validate and promote one review record into clean. Caller owns atomic() and DatasetState.bump()."""
    errors = validate_for_clean_approval(record)
    if errors:
        return False, errors
    record.source_group = RecallRecord.GROUP_CLEAN
    record.review_status = RecallRecord.REVIEW_APPROVED
    record.is_active = True
    record.version += 1
    recompute_derived_fields(record)
    sync_record_relations(record)
    record.save()
    return True, []
