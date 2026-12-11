"""T2.03: mock engine behaviour and the shared contract helpers."""
import copy
import inspect

import pytest
from PIL import Image

from src.modeling import app_api_mock as mock
from src.modeling import app_contract
from src.modeling.app_contract import EngineError, apply_review_guard, validate_dataset
from src.modeling.matching import RecallMatcher
from src.utils.data_utils import read_csv

ALL = {"identity_verified": True, "batch_verified": True, "scope_verified": True}
from src.modeling.app_contract import decide_with_scope_answer  # noqa: E402

IMG = Image.new("RGB", (8, 8), "white")


@pytest.fixture
def fields():
    return mock.extract_images([IMG])["fields"]


def decide(fields, lot=None, product=None, confirmations=None, **kw):
    corrections = {}
    if lot is not None:
        corrections["batch_number"] = lot
    if product is not None:
        corrections["product_name"] = product
    confirmations = confirmations or {}
    if confirmations.get("scope_verified") is True:
        # v0.8 (contract 4.8): scope is answered for the one shown record; simulate the answer "APPLIES".
        return decide_with_scope_answer(mock.decide, fields, corrections, confirmations, mock.MOCK_DATASET, **kw)
    return mock.decide(fields, corrections, confirmations, mock.MOCK_DATASET, **kw)


def test_signatures_follow_contract():
    p = inspect.signature(mock.decide).parameters
    assert list(p) == ["fields", "corrections", "confirmations", "dataset", "input_source"]
    assert p["input_source"].kind is inspect.Parameter.KEYWORD_ONLY
    assert p["input_source"].default == "OCR"
    e = inspect.signature(mock.extract_images).parameters
    assert list(e) == ["images", "variant"] and e["variant"].default == "original"
    assert mock.EngineError is app_contract.EngineError


def test_extract_images_validates_input():
    for bad in ([], [IMG] * 5, ["not-an-image"], IMG):
        with pytest.raises(EngineError) as exc:
            mock.extract_images(bad)
        assert exc.value.code == "INVALID_IMAGE"
    out = mock.extract_images([IMG, IMG])
    assert out["mock"] is True and out["fields"]["batch_number"]["value"] == "0725"


def test_err_lot_raises_ocr_failed_not_a_decision(fields):
    with pytest.raises(EngineError) as exc:
        decide(fields, "ERR", confirmations=ALL)
    assert exc.value.code == "OCR_FAILED"


def test_unknown_input_source_is_value_error(fields):
    with pytest.raises(ValueError):
        decide(fields, confirmations=ALL, input_source="API")


def test_flags_come_only_from_confirmations(fields):
    # Rule 5: correcting the fields must not count as confirming them.
    d = decide(fields, "0725", "SẢN PHẨM MẪU A")
    assert d["status"] == "UNCERTAIN"
    truthy_not_true = {"identity_verified": "true", "batch_verified": 1, "scope_verified": "yes"}
    assert decide(fields, "0725", confirmations=truthy_not_true)["status"] == "UNCERTAIN"
    assert decide(fields, "0725", confirmations=ALL)["status"] == "MATCHED"


def test_ocr_needs_identity_and_batch_manual_does_not(fields):
    scope_only = {"scope_verified": True}
    ocr = decide(fields, "0725", confirmations=scope_only)
    assert (ocr["status"], ocr["reason"]) == ("UNCERTAIN", "VERIFY_OCR_IDENTITY_AND_BATCH")
    manual = decide(fields, "0725", confirmations=scope_only, input_source="MANUAL")
    assert (manual["status"], manual["input_source"]) == ("MATCHED", "MANUAL")


def test_leading_zero_lot_matches_as_string(fields):
    d = decide(fields, "0001", "BÁNH QUY MẪU B", confirmations=ALL)
    assert d["status"] == "MATCHED" and d["evidence"][0]["batch_number"] == "0001"
    assert decide(fields, "1", "BÁNH QUY MẪU B", confirmations=ALL)["status"] != "MATCHED"


def test_all_batches_supplement_needs_confirmation(fields):
    d = decide(fields, "", "NƯỚC TƯƠNG MẪU D")
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "VERIFY_PRODUCT_AND_LOCAL_SCOPE")
    d = decide(fields, "", "NƯỚC TƯƠNG MẪU D", confirmations=ALL)
    assert (d["status"], d["reason"]) == ("MATCHED", "ALL_BATCHES_SCOPE_VERIFIED")


def test_review_guard_blocks_review_all_batches_row():
    # KI-01: the real matcher alone returns MATCHED for a review ALL_BATCHES row.
    ds = copy.deepcopy(mock.MOCK_DATASET)
    ds["review"][0].update(recall_scope="ALL_BATCHES", batch_number="", batch_key="")
    matcher = RecallMatcher(ds["clean"], ds["review"], ds["supplement"])
    query = dict(product_name="SỮA BỘT MẪU C", input_source="OCR", **ALL)
    raw = matcher.match(query, "M2")
    assert raw["status"] == "MATCHED"
    guarded = apply_review_guard(raw, {r["record_id"] for r in ds["review"]})
    assert (guarded["status"], guarded["reason"]) == ("UNCERTAIN", "SOURCE_REVIEW_REQUIRED")
    assert guarded["evidence"] == raw["evidence"]


def test_review_guard_leaves_clean_match_alone(fields):
    d = decide(fields, "0725", confirmations=ALL)
    assert apply_review_guard(d, {"VN-B-MAU-901"}) is d


@pytest.mark.parametrize("mutate, code", [
    (lambda ds: ds.update(clean=[], review=[], supplement=[]), "DATASET_EMPTY"),
    (lambda ds: ds.pop("version"), "DATASET_INVALID"),
    (lambda ds: ds.update(version=""), "DATASET_INVALID"),
    (lambda ds: ds["clean"][0].pop("batch_key"), "DATASET_INVALID"),
    (lambda ds: ds["clean"][0].update(batch_key=None), "DATASET_INVALID"),
    (lambda ds: ds["clean"][0].update(batch_key=725), "DATASET_INVALID"),
    (lambda ds: ds["review"][0].update(record_id="VN-B-MAU-001"), "DATASET_INVALID"),
])
def test_dataset_problems_raise_engine_error_never_a_decision(fields, mutate, code):
    ds = copy.deepcopy(mock.MOCK_DATASET)
    mutate(ds)
    with pytest.raises(EngineError) as exc:
        mock.decide(fields, {}, ALL, ds)
    assert exc.value.code == code


def test_real_csv_snapshot_passes_dataset_validation():
    root = app_contract.__file__.rsplit("src", 1)[0]
    groups = {"clean": "recall_batch_clean", "review": "recall_batch_review",
              "supplement": "recall_supplement"}
    ds = {g: read_csv(f"{root}data/processed/{f}.csv").to_dict("records") for g, f in groups.items()}
    ds["version"] = "csv-2026-12-06"
    validate_dataset(ds)
    assert [len(ds[g]) for g in groups] == [227, 11, 48]


def test_engine_error_rejects_unknown_code():
    with pytest.raises(ValueError):
        EngineError("SOMETHING_ELSE", "x")
