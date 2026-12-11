"""Contract v0.7, section 4.6: near product names are candidates (UNCERTAIN), never evidence.

Real snapshot 06/12/2026: VN-S001 'Thực phẩm bổ sung Sữa hạt dinh dưỡng QA Gold' and
VN-S003 'Sản phẩm dd công thức: NUTRIQUEEN DIABETES' are ALL_BATCHES (no lot);
VN-B001 'Nestlé NAN INFINIPRO A2 1 400g' lot 51240017A1 is SPECIFIC_BATCH.
"""
import pytest

from src.evaluation.equivalence import empty_fields
from src.modeling import app_api, csv_dataset
from src.modeling.app_contract import decide_as_user
from src.modeling.matching_app import AppMatcher, name_tokens

ALL = {"identity_verified": True, "batch_verified": True, "scope_verified": True}


@pytest.fixture(scope="module")
def ds():
    app_api.reset_caches()
    data = csv_dataset.load_recall_dataset()
    yield data
    app_api.reset_caches()


@pytest.fixture(scope="module")
def matcher(ds):
    return AppMatcher(ds["clean"], ds["review"], ds["supplement"])


def _decide(ds, name, lot="", confirmations=ALL, source="MANUAL"):
    return decide_as_user(app_api.decide, empty_fields(), {"product_name": name, "batch_number": lot}, confirmations, ds,
                          input_source=source)


def _cand(d):
    return [c["record_id"] for c in d["candidates"]]


@pytest.mark.parametrize("name", [
    "Thực phẩm bổ sung Sữa hạt dinh dưỡng QA",       # last word left out
    "Sữa hạt dinh dưỡng QA Gold",                    # category words left out
    "Thuc pham bo sung Sua hat dinh duong QA Gold",  # no diacritics
    "Sữa hạt dinh dưỡng QA Gold 400g",                # category left out, one word added
])
@pytest.mark.parametrize("lot", ["", "L001"])
def test_all_batches_near_name_is_candidate_with_or_without_lot(ds, name, lot):
    d = _decide(ds, name, lot)
    assert d["status"] == "UNCERTAIN" and d["evidence"] == []
    assert "VN-S001" in _cand(d)


@pytest.mark.parametrize("lot", ["", "L001"])
def test_brand_and_variant_without_category_prefix(ds, lot):
    d = _decide(ds, "NUTRIQUEEN DIABETES", lot)
    assert d["status"] == "UNCERTAIN" and _cand(d)[0] == "VN-S003"


@pytest.mark.parametrize("source", ["MANUAL", "OCR"])
def test_near_name_never_matched(ds, source):
    for name in ("Sữa hạt dinh dưỡng QA Gold", "Thuc pham bo sung Sua hat dinh duong QA Gold"):
        assert _decide(ds, name, "L001", ALL, source)["status"] != "MATCHED"


def test_exact_name_still_matched(ds):
    d = _decide(ds, "Thực phẩm bổ sung Sữa hạt dinh dưỡng QA Gold", "L001")
    assert (d["status"], d["reason"]) == ("MATCHED", "ALL_BATCHES_SCOPE_VERIFIED")


def test_specific_batch_near_name_with_exact_lot(ds):
    d = _decide(ds, "NAN INFINIPRO A2 1 400g", "51240017A1")
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY") and _cand(d)[0] == "VN-B001"


def test_sibling_product_word_swapped_is_not_near(matcher):
    # one distinctive word swapped: another product of the brand, not a near name
    assert not matcher._name_near("nutriqueen kids", "sản phẩm dd công thức: nutriqueen diabetes")
    assert not matcher._name_near("sữa hạt dinh dưỡng qa silver", "thực phẩm bổ sung sữa hạt dinh dưỡng qa gold")
    # known limit: words left out AND one added reads like a swap, so it is not near either
    assert not matcher._name_near("sữa hạt qa gold 400g", "thực phẩm bổ sung sữa hạt dinh dưỡng qa gold")


def test_generic_words_alone_are_not_near(matcher):
    assert {"thuc", "pham", "bo", "sung"} <= matcher._generic
    assert not matcher._name_near("thực phẩm bổ sung", "thực phẩm bổ sung sữa hạt dinh dưỡng qa gold")


def test_unrelated_names_not_candidates(ds):
    for name in ("Sữa tươi Vinamilk 100% không đường 180ml", "Mì Hảo Hảo tôm chua cay", "Nước mắm Nam Ngư 500ml"):
        d = _decide(ds, name, "L001")
        assert (d["status"], d["reason"]) == ("NOT_MATCHED", "NO_EXACT_RECORD_IN_SNAPSHOT") and d["candidates"] == []


def test_name_tokens_fold_diacritics():
    assert name_tokens("Sữa hạt ĐẬU nành 400g") == {"sua", "hat", "dau", "nanh", "400g"}
