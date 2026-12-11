"""Contract v0.8, section 4.8: scope answered per shown record, confirmation never hides near candidates.

Date: 11/12/2026. Data: tests/fixtures/engine/dataset_min.json ("fixture-1") and the real CSV snapshot 06/12/2026.
"""
import copy
import json
from pathlib import Path

import pytest

from src.evaluation import lot_mutations
from src.evaluation.equivalence import empty_fields
from src.modeling import app_api, csv_dataset
from src.modeling.app_contract import (SCOPE_ANSWERS, bound_scope_answer, decide_with_scope_answer,
                                       scope_answer)

ROOT = Path(__file__).resolve().parents[2]
NAME, LOT, RID = "SẢN PHẨM MẪU A", "0725", "VN-B-MAU-001"
CONFIRMED = {"identity_verified": True, "batch_verified": True}


@pytest.fixture
def ds():
    app_api.reset_caches()
    data = json.loads((ROOT / "tests/fixtures/engine/dataset_min.json").read_text(encoding="utf-8"))
    yield data
    app_api.reset_caches()


def decide(ds, lot=LOT, name=NAME, conf=None, source="MANUAL"):
    return app_api.decide(empty_fields(), {"product_name": name, "batch_number": lot},
                          CONFIRMED if conf is None else conf, ds, input_source=source)


def with_scope(answer, record_id=RID, version="fixture-1", **extra):
    return {**CONFIRMED, **extra, "scope": scope_answer(record_id, version, answer)}


# --------------------------------------------------------------------------- Binding helpers


def test_scope_answer_rejects_unknown_answers():
    assert SCOPE_ANSWERS == ("APPLIES", "NOT_APPLICABLE", "UNKNOWN")
    with pytest.raises(ValueError):
        scope_answer(RID, "fixture-1", "YES")


@pytest.mark.parametrize("raw", [None, "APPLIES", {"record_id": RID, "answer": "APPLIES"},
                                 {"record_id": RID, "dataset_version": "fixture-0", "answer": "APPLIES"},
                                 {"record_id": "", "dataset_version": "fixture-1", "answer": "APPLIES"},
                                 {"record_id": RID, "dataset_version": "fixture-1", "answer": True}])
def test_bound_scope_answer_drops_stale_or_malformed(raw):
    assert bound_scope_answer({"scope": raw}, "fixture-1") is None


# --------------------------------------------------------------------------- Scope step


def test_confirmed_exact_hit_asks_scope_for_one_record(ds):
    d = decide(ds)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "VERIFY_NOTICE_SCOPE")
    assert [e["record_id"] for e in d["evidence"]] == [RID]


def test_bare_scope_flag_is_ignored_on_the_app_path(ds):
    d = decide(ds, conf={**CONFIRMED, "scope_verified": True})
    assert d["reason"] == "VERIFY_NOTICE_SCOPE"


@pytest.mark.parametrize("answer,status,reason", [
    ("APPLIES", "MATCHED", "EXACT_IDENTITY_BATCH_SCOPE"),
    ("NOT_APPLICABLE", "UNCERTAIN", "SCOPE_NOT_APPLICABLE"),
    ("UNKNOWN", "UNCERTAIN", "SCOPE_UNDETERMINED"),
])
def test_scope_answers(ds, answer, status, reason):
    d = decide(ds, conf=with_scope(answer))
    assert (d["status"], d["reason"]) == (status, reason)
    assert d["status"] != "NOT_MATCHED"


@pytest.mark.parametrize("conf", [with_scope("APPLIES", record_id="VN-B-MAU-002"),
                                  with_scope("APPLIES", version="fixture-0")])
def test_answer_for_other_record_or_version_is_not_reused(ds, conf):
    assert decide(ds, conf=conf)["reason"] == "VERIFY_NOTICE_SCOPE"


def test_answer_bound_to_old_version_is_dropped_after_dataset_change(ds):
    ds2 = copy.deepcopy(ds)
    ds2["version"] = "fixture-2"
    assert decide(ds, conf=with_scope("APPLIES"))["status"] == "MATCHED"
    assert decide(ds2, conf=with_scope("APPLIES"))["reason"] == "VERIFY_NOTICE_SCOPE"


@pytest.mark.parametrize("conf", [{"scope": scope_answer(RID, "fixture-1", "APPLIES")},
                                  {"identity_verified": True, "scope": scope_answer(RID, "fixture-1", "APPLIES")}])
def test_scope_answer_never_replaces_ocr_name_and_lot_confirmation(ds, conf):
    d = decide(ds, conf=conf, source="OCR")
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "VERIFY_OCR_IDENTITY_AND_BATCH")


def test_scope_answer_never_overrides_conflict_review_or_conditional(ds):
    conflict = decide(ds, conf=with_scope("APPLIES"), lot=LOT)
    assert conflict["status"] == "MATCHED"  # control
    d = app_api.decide(empty_fields(), {"product_name": NAME, "batch_number": LOT, "package_size": "900 g"},
                       with_scope("APPLIES"), ds, input_source="MANUAL")
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "ATTRIBUTE_CONFLICT")
    review = decide(ds, name="SỮA BỘT MẪU C", lot="0042", conf=with_scope("APPLIES", record_id="VN-B-MAU-901"))
    assert (review["status"], review["reason"]) == ("UNCERTAIN", "SOURCE_REVIEW_REQUIRED")
    cond = decide(ds, name="KẸO DẺO MẪU E", lot="", conf=with_scope("APPLIES", record_id="VN-S-MAU-002"))
    assert (cond["status"], cond["reason"]) == ("UNCERTAIN", "CONDITIONAL_SCOPE_REVIEW")


def test_all_batches_record_asks_then_matches(ds):
    d = decide(ds, name="NƯỚC TƯƠNG MẪU D", lot="")
    assert (d["reason"], [e["record_id"] for e in d["evidence"]]) == ("VERIFY_NOTICE_SCOPE", ["VN-S-MAU-001"])
    d = decide_with_scope_answer(app_api.decide, empty_fields(), {"product_name": "NƯỚC TƯƠNG MẪU D"}, CONFIRMED, ds,
                                 input_source="MANUAL")
    assert (d["status"], d["reason"]) == ("MATCHED", "ALL_BATCHES_SCOPE_VERIFIED")


# --------------------------------------------------------------------------- Near candidates vs verified absence


@pytest.mark.parametrize("lot", ["O725", "0726", "725", "07255", "0-725"])
def test_confirmed_near_lot_is_uncertain_with_candidate(ds, lot):
    d = decide(ds, lot=lot)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert RID in [c["record_id"] for c in d["candidates"]] and d["evidence"] == []


def test_clearly_different_confirmed_lot_is_verified_absent_without_scope(ds):
    d = decide(ds, lot="9999")
    assert (d["status"], d["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
    assert d["candidates"] == []


def test_unconfirmed_lot_never_verified_absent(ds):
    d = decide(ds, lot="9999", conf={"identity_verified": True}, source="OCR")
    assert d["reason"] != "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT"


# --------------------------------------------------------------------------- Mutation pairs on the real snapshot


def test_mutations_are_explicit_single_character_pairs():
    assert ("look_alike", "O725") in lot_mutations.mutations("0725")
    assert ("deletion", "725") in lot_mutations.mutations("0725")
    assert ("digit_substitution", "1725") in lot_mutations.mutations("0725")
    assert all(m != "0725" for _, m in lot_mutations.mutations("0725"))


def test_confirmed_single_character_mutations_never_not_matched_on_snapshot():
    """227 clean lots x every single-character mutation: the app never says NOT_MATCHED (research M2 did)."""
    app_api.reset_caches()
    summary = lot_mutations.run(csv_dataset.load_recall_dataset())
    assert summary["clean_records"] == 227 and summary["pairs"] > 0
    assert summary["app_not_matched_pairs"] == []
    assert not any(k.startswith("NOT_MATCHED") for k in summary["app_v08"])
    assert not any(k.startswith("MATCHED") for k in summary["app_v08"])  # no scope answer was given
    assert summary["research_m2_all_flags"].get("NOT_MATCHED/VERIFIED_LOT_ABSENT_FROM_SNAPSHOT", 0) > 0


def test_confirmed_partial_name_with_the_exact_recalled_lot_is_not_a_verified_absence():
    """Rà soát 11/12 (KI-07, VN-VP066): gõ "HAGASCONE" (tên thật của một sản phẩm khác) + lô 02125 của
    "HAGASCONE FORTE", đã xác nhận: không được NOT_MATCHED; hồ sơ VN-VP066 hiện là ứng viên."""
    from src.evaluation.equivalence import empty_fields  # noqa: PLC0415
    from src.modeling import app_api, csv_dataset  # noqa: PLC0415

    dataset = csv_dataset.load_recall_dataset()
    d = app_api.decide(empty_fields(), {"product_name": "HAGASCONE", "batch_number": "02125"},
                       {"identity_verified": True, "batch_verified": True}, dataset, input_source="MANUAL")
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert "VN-VP066" in [c["record_id"] for c in d["candidates"]]
    other = app_api.decide(empty_fields(), {"product_name": "HAGASCONE", "batch_number": "ZQ9999999"},
                           {"identity_verified": True, "batch_verified": True}, dataset, input_source="MANUAL")
    assert (other["status"], other["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
