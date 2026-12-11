"""Domain helpers for controlled Admin edits and review-to-clean approval (T3.05).

Derived columns are recomputed exclusively with the repository's normalization
functions in `src/utils/data_utils.py` (contract v0.2, R1).
"""
from __future__ import annotations

from urllib.parse import urlparse

from src.utils.data_utils import batch_key, iso_date, name_key

from .columns import CSV_COLUMNS, VALID_SCOPES
from .importer import DATE_COLUMNS
from .models import Product, RecallNotice, RecallRecord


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
    elif len(name_key(record.product_name)) > RecallRecord._meta.get_field('product_key').max_length:
        errors.append('Tên sản phẩm quá dài: khóa chuẩn hóa vượt 500 ký tự.')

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
    """Point `record.product` / `record.notice` at the entities matching the record's fields.

    Editing one record never rewrites a Product or RecallNotice shared with other records:
    an existing entity is reused as is, a missing one is created from this record. Shared
    fields are changed on the Product or RecallNotice page, which syncs all records (ADM-16).
    """
    row = {col: getattr(record, col) for col in CSV_COLUMNS}
    keys = {k: row[k] for k in ('product_key', 'manufacturer_key', 'package_key')}
    record.product, _ = Product.objects.get_or_create(
        **keys, defaults={k: row[k] for k in PRODUCT_SYNC_FIELDS})
    record.notice, _ = RecallNotice.objects.get_or_create(
        recall_id=row['recall_id'], defaults={k: row[k] for k in NOTICE_SYNC_FIELDS})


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


def matching_snapshot(record: RecallRecord) -> tuple:
    """Everything the matcher and the DB adapter read from a record (R5 visibility + 62 columns)."""
    return (
        record.source_group,
        record.review_status,
        record.is_active,
        *(getattr(record, col) for col in CSV_COLUMNS),
    )


# Fields a Product or RecallNotice edit pushes down to its RecallRecords (ADM-16).
PRODUCT_SYNC_FIELDS = ('product_name', 'brand', 'product_category', 'manufacturer', 'package_size')
NOTICE_SYNC_FIELDS = ('document_number', 'issuing_authority', 'notice_date', 'recall_type', 'source_url')


def product_identity(product_name: str, manufacturer: str, package_size: str) -> dict:
    """Product identity keys, computed with the repo normalization (R1)."""
    return {
        'product_key': name_key(product_name),
        'manufacturer_key': name_key(manufacturer),
        'package_key': name_key(package_size),
    }


def apply_related_values(record: RecallRecord, values: dict) -> bool:
    """Copy synced fields onto a record and recompute derived columns.

    Returns True if the record's matching data changed (caller bumps versions and saves).
    """
    before = matching_snapshot(record)
    for name, value in values.items():
        setattr(record, name, value)
    recompute_derived_fields(record)
    return matching_snapshot(record) != before


def related_value_errors(records, values: dict) -> list[str]:
    """Business-rule errors the synced values would cause, checked on unsaved copies."""
    errors: list[str] = []
    for record in records:
        apply_related_values(record, values)
        for message in validate_record_business_rules(record):
            errors.append(f'{record.record_id}: {message}')
    return errors
