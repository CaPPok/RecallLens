"""Audit trail helpers (ADM-19).

Every Admin, import and restore change to recall data writes one `AuditEntry` in the
same transaction as the change. Only changed fields are stored for updates; create
and delete store a full snapshot so a record can be rebuilt by hand.
"""
from __future__ import annotations

from .columns import CSV_COLUMNS
from .models import AuditEntry, DatasetState, Product, RecallNotice, RecallRecord

RECORD_AUDIT_FIELDS = ('source_group', 'review_status', 'is_active', *CSV_COLUMNS)
PRODUCT_AUDIT_FIELDS = ('product_name', 'brand', 'product_category', 'manufacturer', 'package_size',
                        'product_key', 'manufacturer_key', 'package_key')
NOTICE_AUDIT_FIELDS = ('recall_id', 'document_number', 'issuing_authority', 'notice_date',
                       'recall_type', 'source_url')

# Edits by these actions make the actor ineligible to approve the same record (ADM-21).
AUTHORING_ACTIONS = (AuditEntry.CREATE, AuditEntry.UPDATE, AuditEntry.SYNC)


def audit_fields(obj) -> tuple[str, ...]:
    if isinstance(obj, RecallRecord):
        return RECORD_AUDIT_FIELDS
    if isinstance(obj, Product):
        return PRODUCT_AUDIT_FIELDS
    if isinstance(obj, RecallNotice):
        return NOTICE_AUDIT_FIELDS
    raise TypeError(f'Không có danh sách trường kiểm toán cho {type(obj).__name__}')


def snapshot(obj, fields=None) -> dict:
    """Plain JSON-safe values of the audited fields."""
    out = {}
    for name in fields or audit_fields(obj):
        value = getattr(obj, name)
        out[name] = value if isinstance(value, (str, bool, int)) or value is None else str(value)
    return out


def diff(before: dict, after: dict) -> tuple[dict, dict]:
    """Keep only keys whose value changed."""
    changed = [k for k in after if before.get(k) != after.get(k)]
    return {k: before.get(k) for k in changed}, {k: after[k] for k in changed}


def _actor(user):
    if user is not None and getattr(user, 'is_authenticated', False):
        return user, user.get_username()
    return None, ''


def log_change(user, action: str, obj=None, *, reason: str = '', before=None, after=None,
               model_name: str = '', object_id: str = '', object_repr: str = '',
               actor_username: str = '') -> AuditEntry:
    """Write one audit entry. Call inside the transaction that made the change."""
    actor, username = _actor(user)
    state = DatasetState.current()
    record_id = obj.record_id if isinstance(obj, RecallRecord) else ''
    return AuditEntry.objects.create(
        actor=actor,
        actor_username=username or actor_username,
        action=action,
        model_name=model_name or (obj._meta.model_name if obj is not None else ''),
        object_id=object_id or (str(obj.pk) if obj is not None and obj.pk is not None else ''),
        record_id=record_id,
        object_repr=(object_repr or (str(obj) if obj is not None else ''))[:255],
        reason=reason or '',
        before=before or {},
        after=after or {},
        dataset_version=state.version if state else None,
    )


def authored_by(record: RecallRecord, user) -> bool:
    """True if `user` created or edited this record (four-eyes rule, ADM-21)."""
    if user is None or not getattr(user, 'is_authenticated', False):
        return False
    return AuditEntry.objects.filter(
        record_id=record.record_id, actor=user, action__in=AUTHORING_ACTIONS).exists()
