"""Read service and version-cached DB dataset adapter (T3.04, T3.06).

`load_recall_dataset()` follows contract v0.2 section 5. This module never imports
`src.modeling`; `app/scanner/engine_client.py` wraps its exceptions as
`EngineError("DATASET_LOAD_FAILED")`.
"""
from __future__ import annotations

import threading

from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q

from .columns import CSV_COLUMNS
from .models import DatasetState, RecallRecord

_CACHE_LOCK = threading.Lock()
_DATASET_CACHE: dict[str, object] = {'key': None, 'data': None}

LIST_FIELDS = (
    'id', 'record_id', 'recall_id', 'product_name', 'brand', 'package_size',
    'batch_number', 'manufacturer', 'responsible_company', 'recall_scope',
    'geographic_scope', 'notice_date', 'document_number', 'issuing_authority',
    'status_as_of_snapshot', 'source_url', 'source_group', 'review_status', 'is_active',
)


def clear_dataset_cache() -> None:
    """Clear the in-process dataset cache (used in tests and manual resets)."""
    with _CACHE_LOCK:
        _DATASET_CACHE['key'] = None
        _DATASET_CACHE['data'] = None


def _format_version(state: DatasetState | None) -> str:
    if state is None:
        return 'empty#0'
    return f'{state.snapshot_label or "unlabelled"}#{state.version}'


def dataset_version() -> str:
    """`<snapshot_label>#<DatasetState.version>` (R6). Before any import: `empty#0`."""
    return _format_version(DatasetState.current())


def _group_q(group: str) -> Q:
    """R5 visibility of one group. The single source of truth for every reader below.

    clean, supplement: `is_active=True` only. review: every row except `rejected`,
    including inactive ones, because review rows only ever lead to UNCERTAIN.
    """
    if group == RecallRecord.GROUP_REVIEW:
        return Q(source_group=group) & ~Q(review_status=RecallRecord.REVIEW_REJECTED)
    return Q(source_group=group, is_active=True)


GROUPS = (RecallRecord.GROUP_CLEAN, RecallRecord.GROUP_REVIEW, RecallRecord.GROUP_SUPPLEMENT)


def _visible_q() -> Q:
    return _group_q(GROUPS[0]) | _group_q(GROUPS[1]) | _group_q(GROUPS[2])


def _publish_cache(key, data: dict) -> None:
    with _CACHE_LOCK:
        _DATASET_CACHE['key'] = key
        _DATASET_CACHE['data'] = data


def _as_dicts(queryset) -> list[dict]:
    # values_list keeps the exact stored strings; no Django id leaves this function.
    return [dict(zip(CSV_COLUMNS, values)) for values in queryset.values_list(*CSV_COLUMNS)]


def _clone_dataset(dataset: dict) -> dict:
    return {
        'clean': [dict(row) for row in dataset['clean']],
        'review': [dict(row) for row in dataset['review']],
        'supplement': [dict(row) for row in dataset['supplement']],
        'version': dataset['version'],
    }


def load_recall_dataset() -> dict:
    """Return {"clean", "review", "supplement": list[dict], "version": str}.

    - Each dict has exactly the 62 CSV keys, every value a `str` ("" when missing).
    - clean and supplement: active rows only. review: every row not rejected (R5),
      because review rows only ever lead to UNCERTAIN.
    - Cached in-process by `(snapshot_label, DatasetState.version)` and automatically
      invalidated whenever `DatasetState.version` changes (T3.06). The cache is only
      filled after the outermost transaction commits, so a rolled-back version (whose
      number may be reused by a later commit) is never served from cache.
    - An empty DB returns three empty lists; the engine raises DATASET_EMPTY.
    """
    state = DatasetState.current()
    cache_key = (state.snapshot_label, state.version) if state is not None else None
    if cache_key is not None:
        with _CACHE_LOCK:
            if _DATASET_CACHE['key'] == cache_key and _DATASET_CACHE['data'] is not None:
                return _clone_dataset(_DATASET_CACHE['data'])

    records = RecallRecord.objects.order_by('record_id')
    with transaction.atomic():  # one consistent read of version and rows
        state = DatasetState.current()
        version = _format_version(state)
        fresh = {group: _as_dicts(records.filter(_group_q(group))) for group in GROUPS}
        fresh['version'] = version
        if state is not None:
            # Runs right after our own atomic block when it is the outermost one, after the
            # caller's commit otherwise, and never if that transaction rolls back.
            key, snapshot = (state.snapshot_label, state.version), _clone_dataset(fresh)
            transaction.on_commit(lambda: _publish_cache(key, snapshot))
    return fresh


def _public_queryset():
    """Records visible to the public catalog: exactly the rows `load_recall_dataset()` returns (R5)."""
    return RecallRecord.objects.filter(_visible_q()).order_by('record_id')


def get_dataset_state() -> dict:
    """Return current snapshot label, integer version, formatted tag, timestamp, and counts."""
    with transaction.atomic():
        state = DatasetState.current()
        counts = {group: RecallRecord.objects.filter(_group_q(group)).count() for group in GROUPS}
    clean, review, supplement = (counts[group] for group in GROUPS)
    return {
        'snapshot_label': state.snapshot_label if state else '',
        'version': state.version if state else 0,
        'version_tag': _format_version(state),
        'updated_at': state.updated_at if state else None,
        'counts': {
            'clean': clean,
            'review': review,
            'supplement': supplement,
            'total': clean + review + supplement,
        },
    }


def list_records(filters: dict | None = None, page: int = 1, page_size: int = 20) -> dict:
    """Paginated read service for public catalog (`/catalog/`), filtered by name, batch, source."""
    filters = filters or {}
    qs = _public_queryset()

    product_name = (filters.get('product_name') or filters.get('name') or '').strip()
    if product_name:
        qs = qs.filter(product_name__icontains=product_name)

    batch_number = (filters.get('batch_number') or filters.get('batch') or '').strip()
    if batch_number:
        qs = qs.filter(batch_number__icontains=batch_number)

    source = (filters.get('source') or '').strip()
    if source:
        qs = qs.filter(
            Q(issuing_authority__icontains=source)
            | Q(document_number__icontains=source)
            | Q(source_url__icontains=source)
        )

    query = (filters.get('q') or '').strip()
    if query:
        qs = qs.filter(
            Q(product_name__icontains=query)
            | Q(batch_number__icontains=query)
            | Q(document_number__icontains=query)
            | Q(manufacturer__icontains=query)
            | Q(issuing_authority__icontains=query)
            | Q(record_id__icontains=query)
        )

    source_group = (filters.get('source_group') or '').strip()
    if source_group:
        qs = qs.filter(source_group=source_group)

    recall_scope = (filters.get('recall_scope') or '').strip()
    if recall_scope:
        qs = qs.filter(recall_scope=recall_scope)

    try:
        page_size = max(1, min(int(page_size), 100))
    except (TypeError, ValueError):
        page_size = 20
    paginator = Paginator(qs.values(*LIST_FIELDS), page_size)
    page_obj = paginator.get_page(page)
    return {
        'items': list(page_obj.object_list),
        'page': page_obj.number,
        'page_size': page_size,
        'num_pages': paginator.num_pages,
        'total': paginator.count,
        'has_next': page_obj.has_next(),
        'has_previous': page_obj.has_previous(),
    }


def get_record(record_id_or_pk: int | str) -> dict | None:
    """Fetch one public record by primary key or `record_id`, returning None if absent."""
    qs = _public_queryset()
    rec = None
    if isinstance(record_id_or_pk, int) or str(record_id_or_pk).strip().isdigit():
        rec = qs.filter(pk=int(str(record_id_or_pk).strip())).first()
    if rec is None:
        rec = qs.filter(record_id=str(record_id_or_pk).strip()).first()
    if rec is None:
        return None
    data = {
        'id': rec.pk,
        'source_group': rec.source_group,
        'review_status': rec.review_status,
        'is_active': rec.is_active,
        'version': rec.version,
    }
    for col in CSV_COLUMNS:
        data[col] = getattr(rec, col)
    return data
