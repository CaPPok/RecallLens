"""T2.07: `decide()` on the DB adapter (`recalls.repository.load_recall_dataset`).

Real 06/12/2026 snapshot imported into the test DB with `import_recalls`. Covers contract 8.1 on
the DB adapter and TC02-TC04, TC06 (docs/SPEC_SEED.md) on DB data. ARTIFACTS_MISSING is covered
in `test_app_api.py` and `tests/scanner/test_scanner_engine_client.py`.
"""
import os

import pytest
from django.core.management import call_command
from django.db import transaction

from recalls.models import DatasetState, RecallRecord
from recalls.repository import clear_dataset_cache, load_recall_dataset
from src.evaluation.equivalence import empty_fields
from src.modeling import app_api
from src.modeling.app_contract import decide_as_user
from src.modeling.app_contract import EngineError
from test_csv_dataset_contract import assert_dataset_contract

ALL = {"identity_verified": True, "batch_verified": True, "scope_verified": True}
pytestmark = pytest.mark.django_db


@pytest.fixture
def db_ds():
    with open(os.devnull, "w") as sink:
        call_command("import_recalls", "--json", stdout=sink)
    clear_dataset_cache()
    app_api.reset_caches()  # matcher cache is keyed by version; test DBs reuse "2026-12-06#1"
    yield load_recall_dataset()
    app_api.reset_caches()


def _row(ds, group, record_id):
    return next(r for r in ds[group] if r["record_id"] == record_id)


def _decide(ds, corrections, confirmations=ALL, *, source="MANUAL", fields=None):
    return decide_as_user(app_api.decide, fields or empty_fields(), corrections, confirmations, ds, input_source=source)


def _ids(decision, key="evidence"):
    return [e["record_id"] for e in decision[key]]


def test_db_adapter_meets_contract(db_ds):
    assert_dataset_contract(db_ds)
    assert db_ds["version"] == "2026-12-06#1"


def test_tc02_exact_identity_batch_scope(db_ds):
    r = _row(db_ds, "clean", "VN-B001")
    d = _decide(db_ds, {"product_name": r["product_name"], "batch_number": r["batch_number"]})
    assert (d["status"], d["reason"]) == ("MATCHED", "EXACT_IDENTITY_BATCH_SCOPE")
    assert _ids(d) == ["VN-B001"] and d["dataset_version"] == "2026-12-06#1"


def test_tc03_same_name_other_verified_lot(db_ds):
    r = _row(db_ds, "clean", "VN-B001")
    d = _decide(db_ds, {"product_name": r["product_name"], "batch_number": "ZZ9999"})
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")


def test_tc04_leading_zero_and_letter_o(db_ds):
    r = _row(db_ds, "clean", "VN-VP002")
    assert r["batch_number"] == "0725"  # str, leading zero kept through the DB
    exact = _decide(db_ds, {"product_name": r["product_name"], "batch_number": "0725"})
    assert exact["status"] == "MATCHED" and _ids(exact) == ["VN-VP002"]
    # Contract 4.8 (v0.8): "O725" is never rewritten to 0725, and whether or not the lot is confirmed the recalled
    # 0725 stays a candidate: UNCERTAIN, never a verified absence.
    q = {"product_name": r["product_name"], "batch_number": "O725"}
    near = _decide(db_ds, q, {"identity_verified": True, "scope_verified": True})
    assert (near["status"], near["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert "VN-VP002" in _ids(near, "candidates") and _ids(near) == []
    confirmed = _decide(db_ds, q)
    assert (confirmed["status"], confirmed["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert "VN-VP002" in _ids(confirmed, "candidates") and _ids(confirmed) == []


def test_tc04_missing_batch(db_ds):
    r = _row(db_ds, "clean", "VN-VP002")
    d = _decide(db_ds, {"product_name": r["product_name"]})
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "MISSING_BATCH")


def test_tc04_conflicting_ocr_values(db_ds):
    fields = empty_fields()
    fields["product_name"].update(value="", state="SUGGESTED", suggestions=["Michi viên khớp 1500 Extra"])
    fields["batch_number"].update(state="AMBIGUOUS", raw=["0725", "0726"],
                                  candidates=[{"value": "0725"}, {"value": "0726"}])
    d = _decide(db_ds, {}, source="OCR", fields=fields)
    assert d["status"] == "UNCERTAIN"


def test_tc04_review_record_never_matched(db_ds):
    for r in db_ds["review"]:
        d = _decide(db_ds, {"product_name": r["product_name"], "batch_number": r["batch_number"]})
        assert d["status"] != "MATCHED", r["record_id"]
    r = _row(db_ds, "review", "VN-VP028")
    d = _decide(db_ds, {"product_name": r["product_name"], "batch_number": r["batch_number"]})
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "SOURCE_REVIEW_REQUIRED")


def test_ocr_source_needs_identity_and_batch_flags(db_ds):
    r = _row(db_ds, "clean", "VN-B001")
    d = _decide(db_ds, {"product_name": r["product_name"], "batch_number": r["batch_number"]},
                {"scope_verified": True}, source="OCR")
    assert d["status"] != "MATCHED"


def test_tc06_all_batches_needs_scope(db_ds):
    r = _row(db_ds, "supplement", "VN-S001")
    assert r["recall_scope"] == "ALL_BATCHES" and r["batch_number"] == ""
    yes = _decide(db_ds, {"product_name": r["product_name"]}, {"identity_verified": True, "scope_verified": True})
    assert (yes["status"], yes["reason"]) == ("MATCHED", "ALL_BATCHES_SCOPE_VERIFIED")
    no = _decide(db_ds, {"product_name": r["product_name"]}, {"identity_verified": True})
    assert no["status"] == "UNCERTAIN"


def test_tc06_conditional_never_matched(db_ds):
    r = _row(db_ds, "supplement", "VN-S048")
    assert r["recall_scope"] == "CONDITIONAL"
    for scope in (True, False):
        d = _decide(db_ds, {"product_name": r["product_name"]}, {"identity_verified": True, "scope_verified": scope})
        assert (d["status"], d["reason"]) == ("UNCERTAIN", "CONDITIONAL_SCOPE_REVIEW")


def test_empty_db_is_dataset_empty():
    clear_dataset_cache()
    app_api.reset_caches()
    ds = load_recall_dataset()
    assert ds["version"] == "empty#0" and not (ds["clean"] or ds["review"] or ds["supplement"])
    with pytest.raises(EngineError) as exc:
        _decide(ds, {"product_name": "X", "batch_number": "1"})
    assert exc.value.code == "DATASET_EMPTY"


def test_version_change_rebuilds_matcher(db_ds):
    r = _row(db_ds, "clean", "VN-B001")
    q = {"product_name": r["product_name"], "batch_number": r["batch_number"]}
    assert _decide(db_ds, q)["status"] == "MATCHED"
    with transaction.atomic():
        RecallRecord.objects.filter(record_id="VN-B001").update(is_active=False)
        DatasetState.bump()
    again = load_recall_dataset()
    assert again["version"] == "2026-12-06#2"
    assert "VN-B001" not in {x["record_id"] for x in again["clean"]}
    d = _decide(again, q)
    assert d["status"] != "MATCHED" and "VN-B001" not in _ids(d)
    assert app_api._MATCHER["version"] == "2026-12-06#2"


def test_engine_client_real_db(db_ds, settings):
    """App path: RECALLLENS_ENGINE=real, RECALLLENS_DATASET=db goes through engine_client to app_api."""
    from scanner import engine_client

    settings.RECALLLENS_ENGINE, settings.RECALLLENS_DATASET = "real", "db"
    ds = engine_client.load_dataset()
    assert ds["version"] == engine_client.dataset_version() == "2026-12-06#1"
    r = _row(ds, "clean", "VN-B001")
    d = decide_as_user(engine_client.decide, empty_fields(), {"product_name": r["product_name"], "batch_number": r["batch_number"]},
                             ALL, ds, input_source="MANUAL")
    assert d["status"] == "MATCHED" and d["dataset_version"] == "2026-12-06#1"
