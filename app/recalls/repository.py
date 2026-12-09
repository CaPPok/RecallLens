"""Read access to recall data for the engine and the UI (T3.04).

`load_recall_dataset()` follows contract v0.2 section 5. This module never imports
`src.modeling`; `app/scanner/engine_client.py` wraps its exceptions as
`EngineError("DATASET_LOAD_FAILED")`.
"""
from django.db import transaction

from .columns import CSV_COLUMNS
from .models import DatasetState, RecallRecord


def dataset_version() -> str:
    """`<snapshot_label>#<DatasetState.version>` (R6). Before any import: `empty#0`."""
    state = DatasetState.current()
    if state is None:
        return 'empty#0'
    return f'{state.snapshot_label or "unlabelled"}#{state.version}'


def _as_dicts(queryset) -> list[dict]:
    # values_list keeps the exact stored strings; no Django id leaves this function.
    return [dict(zip(CSV_COLUMNS, values)) for values in queryset.values_list(*CSV_COLUMNS)]


def load_recall_dataset() -> dict:
    """Return {"clean", "review", "supplement": list[dict], "version": str}.

    - Each dict has exactly the 62 CSV keys, every value a `str` ("" when missing).
    - clean and supplement: active rows only. review: every row not rejected (R5),
      because review rows only ever lead to UNCERTAIN.
    - An empty DB returns three empty lists; the engine raises DATASET_EMPTY.
    """
    records = RecallRecord.objects.order_by('record_id')
    with transaction.atomic():  # one consistent read of version and rows
        version = dataset_version()
        result = {
            'clean': _as_dicts(records.filter(source_group=RecallRecord.GROUP_CLEAN, is_active=True)),
            'review': _as_dicts(records.filter(source_group=RecallRecord.GROUP_REVIEW)
                                .exclude(review_status=RecallRecord.REVIEW_REJECTED)),
            'supplement': _as_dicts(records.filter(source_group=RecallRecord.GROUP_SUPPLEMENT, is_active=True)),
        }
    result['version'] = version
    return result
