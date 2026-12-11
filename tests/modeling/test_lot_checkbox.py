"""Contract v0.7, section 4.6: lot comparison follows the user's lot checkbox (`batch_verified`).

- Use case 1, box ticked: the typed lot is compared exactly; a near or look-alike lot is not a candidate.
- Use case 2, box not ticked: a lot within one edit or with the same look-alike shape (O/0, I/L/1, S/5, B/8,
  Z/2, G/6, separators) is a candidate, and the decision is UNCERTAIN. The shape never confirms a lot.
Real snapshot 06/12/2026: VN-B001 = Nestlé NAN INFINIPRO A2 1 400g, lot 51240017A1, SPECIFIC_BATCH.
"""
import pytest

from src.evaluation.equivalence import empty_fields
from src.modeling import app_api, csv_dataset
from src.modeling.matching_app import lot_shape

LOT = "51240017A1"
NAME_TICK = {"identity_verified": True, "scope_verified": True}
ALL = {**NAME_TICK, "batch_verified": True}


@pytest.fixture(scope="module")
def ds():
    app_api.reset_caches()
    data = csv_dataset.load_recall_dataset()
    yield data
    app_api.reset_caches()


@pytest.fixture(scope="module")
def name(ds):
    row = next(r for r in ds["clean"] if r["record_id"] == "VN-B001")
    assert row["batch_number"] == LOT
    return row["product_name"]


def _decide(ds, name, lot, confirmations, source="MANUAL"):
    return app_api.decide(empty_fields(), {"product_name": name, "batch_number": lot}, confirmations, ds,
                          input_source=source)


def _cand(d):
    return [c["record_id"] for c in d["candidates"]]


@pytest.mark.parametrize("source", ["MANUAL", "OCR"])
@pytest.mark.parametrize("lot", ["5124O017A1", "5I240017A1", "5124-0017A1", "5124OO17A1", "51240017A2"])
def test_use_case_2_lot_not_ticked_near_lot_is_uncertain(ds, name, lot, source):
    d = _decide(ds, name, lot, NAME_TICK, source)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert "VN-B001" in _cand(d) and d["evidence"] == []


@pytest.mark.parametrize("source", ["MANUAL", "OCR"])
@pytest.mark.parametrize("lot", ["5124O017A1", "5I240017A1", "5124-0017A1", "5124OO17A1", "51240017A2"])
def test_use_case_1_lot_ticked_compared_exactly(ds, name, lot, source):
    d = _decide(ds, name, lot, ALL, source)
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
    assert "VN-B001" not in _cand(d)


def test_use_case_1_lot_ticked_name_not_ticked_ocr_still_needs_name(ds, name):
    d = _decide(ds, name, "5124O017A1", {"batch_verified": True, "scope_verified": True}, "OCR")
    assert d["status"] == "UNCERTAIN" and "VN-B001" not in _cand(d)


@pytest.mark.parametrize("confirmations", [NAME_TICK, ALL])
def test_exact_lot_matches_whether_ticked_or_not_manual(ds, name, confirmations):
    d = _decide(ds, name, LOT, confirmations)
    assert (d["status"], d["reason"]) == ("MATCHED", "EXACT_IDENTITY_BATCH_SCOPE")


@pytest.mark.parametrize("confirmations", [NAME_TICK, ALL])
def test_case_only_difference_is_never_not_matched(ds, name, confirmations):
    d = _decide(ds, name, LOT.lower(), confirmations)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert "VN-B001" in _cand(d)


def test_unrelated_lot_not_a_candidate_either_way(ds, name):
    for confirmations in (NAME_TICK, ALL):
        assert "VN-B001" not in _cand(_decide(ds, name, "ZZ9999", confirmations))


def test_lot_shape_merges_look_alikes_only():
    assert lot_shape("5124O017a1") == lot_shape("5124-0017A1") == lot_shape("51240017A1")
    assert lot_shape("51240017A2") != lot_shape("51240017A1")


@pytest.mark.parametrize("confirmations", [{}, NAME_TICK, ALL])
@pytest.mark.parametrize("source", ["MANUAL", "OCR"])
def test_look_alike_lot_never_matched(ds, name, confirmations, source):
    assert _decide(ds, name, "5124O017A1", confirmations, source)["status"] != "MATCHED"
