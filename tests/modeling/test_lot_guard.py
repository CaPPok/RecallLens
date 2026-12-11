"""Contract v0.4, section 4.6 (KI-07): a recalled lot with a name that matches no record is never NOT_MATCHED."""
import pytest

from src.evaluation.equivalence import empty_fields
from src.modeling import app_api, csv_dataset

ALL = {"identity_verified": True, "batch_verified": True, "scope_verified": True}


@pytest.fixture(scope="module")
def ds():
    return csv_dataset.load_recall_dataset()


def _decide(ds, name, lot, conf=ALL, source="MANUAL"):
    return app_api.decide(empty_fields(), {"product_name": name, "batch_number": lot}, conf, ds, input_source=source)


@pytest.mark.parametrize("name", ["Nestle NAN", "Sữa NAN", "abc"])
@pytest.mark.parametrize("source", ["MANUAL", "OCR"])
def test_recalled_lot_with_unknown_name_is_uncertain(ds, name, source):
    d = _decide(ds, name, "51700017C2", source=source)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert [c["record_id"] for c in d["candidates"]] == ["VN-B015"] and d["evidence"] == []
    assert d["candidates"][0]["batch_edit_distance"] == 0


def test_case_ignored_but_no_o0_swap(ds):
    assert _decide(ds, "Nestle NAN", "51700017c2")["status"] == "UNCERTAIN"
    d = _decide(ds, "abc", "O725")                      # records hold 0725, not O725
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "NO_EXACT_RECORD_IN_SNAPSHOT")
    d = _decide(ds, "abc", "0725")
    assert d["status"] == "UNCERTAIN" and all(c["batch_number"] == "0725" for c in d["candidates"])
    assert len(d["candidates"]) <= 10


def test_unknown_lot_still_not_matched(ds):
    d = _decide(ds, "Nestle NAN", "60010017A1")
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "NO_EXACT_RECORD_IN_SNAPSHOT")


def test_known_name_other_lot_unchanged(ds):
    # name matches a record exactly and the user confirmed the lot: M2 result kept (DEMO_SCRIPT case 2)
    d = _decide(ds, "Nestlé NAN OPTIPRO PLUS 2 800g", "60010017A1")
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
    assert _decide(ds, "Nestlé NAN OPTIPRO PLUS 2 800g", "51700017C2")["status"] == "MATCHED"


def test_review_lot_is_candidate_never_matched(ds):
    rows = ds["clean"] + ds["review"]
    rec = min(ds["review"], key=lambda r: sum(x["batch_key"].upper() == r["batch_key"].upper() for x in rows))
    d = _decide(ds, "zzz unknown", rec["batch_number"])
    assert d["status"] == "UNCERTAIN"
    assert rec["record_id"] in [c["record_id"] for c in d["candidates"]]
