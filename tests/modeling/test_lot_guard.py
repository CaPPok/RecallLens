"""Contract v0.4, section 4.6 (KI-07): a recalled lot with a name that matches no record is never NOT_MATCHED."""
import pytest

from src.evaluation.equivalence import empty_fields
from src.modeling import app_api, csv_dataset
from src.modeling.app_contract import decide_as_user

ALL = {"identity_verified": True, "batch_verified": True, "scope_verified": True}


@pytest.fixture(scope="module")
def ds():
    return csv_dataset.load_recall_dataset()


def _decide(ds, name, lot, conf=ALL, source="MANUAL"):
    return decide_as_user(app_api.decide, empty_fields(), {"product_name": name, "batch_number": lot}, conf, ds, input_source=source)


@pytest.mark.parametrize("name", ["Nestle NAN", "Sữa NAN", "abc"])
@pytest.mark.parametrize("source", ["MANUAL", "OCR"])
def test_recalled_lot_with_unknown_name_is_uncertain(ds, name, source):
    d = _decide(ds, name, "51700017C2", source=source)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    ids = [c["record_id"] for c in d["candidates"]]
    # v0.8: near lots stay candidates after confirmation, so a near-named record one edit away may follow.
    assert ids[0] == "VN-B015" and set(ids) <= {"VN-B015", "VN-B010"} and d["evidence"] == []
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


# --------------------------------------------------------------------------- batch_references (v0.5, section 4.7)


def test_same_lot_other_name_listed_as_reference(ds):
    # name of another NAN record, lot of VN-B015: still NOT_MATCHED, VN-B015 listed for reference
    d = _decide(ds, "Nestlé NAN INFINIPRO A2 1 400g", "51700017C2")
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
    assert [r["record_id"] for r in d["batch_references"]] == ["VN-B015"]
    assert d["batch_references"][0]["batch_number"] == "51700017C2"


def test_references_exclude_evidence_and_never_change_status(ds):
    d = _decide(ds, "Nestlé NAN OPTIPRO PLUS 2 800g", "51700017C2")
    assert d["status"] == "MATCHED" and d["batch_references"] == []
    d = _decide(ds, "Michi viên khớp 1500 Extra", "0725")
    assert d["status"] == "MATCHED"
    ids = [r["record_id"] for r in d["batch_references"]]
    assert "VN-VP002" not in ids and ids and all(r["batch_number"] == "0725" for r in d["batch_references"])
    assert len(ids) <= 20


def test_no_lot_or_unknown_lot_has_no_references(ds):
    assert _decide(ds, "Nestle NAN", "")["batch_references"] == []
    assert _decide(ds, "Nestle NAN", "60010017A1")["batch_references"] == []
    assert _decide(ds, "abc", "O725")["batch_references"] == []    # no O/0 swap
