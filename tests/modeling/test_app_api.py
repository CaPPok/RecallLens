"""T2.05: real wrapper behaviour (docs/APP_INTEGRATION.md section 8.2).

The OCR model is replaced by a fake engine returning fixed lines, so these tests run
offline and fast; the real RapidOCR path is covered by scripts/smoke_env.py.
"""
import copy
import inspect
import json
from pathlib import Path

import pytest
from PIL import Image

from src.modeling import app_api, app_api_mock, app_contract
from src.modeling.app_contract import EngineError
from src.modeling.matching import RecallMatcher
from src.modeling.pipeline import analyze_images

ROOT = Path(__file__).resolve().parents[2]
DATASET_MIN = json.loads((ROOT / "tests/fixtures/engine/dataset_min.json").read_text(encoding="utf-8"))
ALL = {"identity_verified": True, "batch_verified": True, "scope_verified": True}
IMG = Image.new("RGB", (64, 48), "white")


class FakeEngine:
    """Stands in for RapidEngine: same `recognize` interface, fixed mock OCR lines."""

    def __init__(self, fail=False):
        self.fail, self.calls = fail, 0

    def recognize(self, arr):
        self.calls += 1
        if self.fail:
            raise RuntimeError("onnx session crashed")
        return [{k: copy.deepcopy(v) for k, v in line.items()} for line in app_api_mock.MOCK_OCR_LINES]


@pytest.fixture(autouse=True)
def fresh_engine(monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(app_api, "_ENGINE", None)
    monkeypatch.setattr(app_api, "_create_engine", lambda: engine)
    app_api.reset_caches()
    yield engine
    app_api.reset_caches()


@pytest.fixture
def ds():
    return copy.deepcopy(DATASET_MIN)


@pytest.fixture
def fields():
    return app_api.extract_images([IMG])["fields"]


def run(fields, ds, lot=None, product=None, confirmations=None, **kw):
    corrections = {}
    if lot is not None:
        corrections["batch_number"] = lot
    if product is not None:
        corrections["product_name"] = product
    confirmations = confirmations or {}
    if confirmations.get("scope_verified") is True:
        # v0.8 (contract 4.8): scope is answered for the one shown record; simulate the user answering "APPLIES".
        return app_contract.decide_with_scope_answer(app_api.decide, fields, corrections, confirmations, ds, **kw)
    return app_api.decide(fields, corrections, confirmations, ds, **kw)


# --------------------------------------------------------------------------- Signatures


def test_signatures_match_mock_and_contract():
    for name in ("extract_images", "decide"):
        assert inspect.signature(getattr(app_api, name)).parameters.keys() == \
            inspect.signature(getattr(app_api_mock, name)).parameters.keys()
    p = inspect.signature(app_api.decide).parameters
    assert p["input_source"].kind is inspect.Parameter.KEYWORD_ONLY and p["input_source"].default == "OCR"
    assert app_api.EngineError is app_contract.EngineError


# --------------------------------------------------------------------------- extract_images


def test_extract_images_output_shape(fresh_engine):
    out = app_api.extract_images([IMG, IMG])
    assert set(out) == {"ocr_lines", "fields"}
    assert [line["image_index"] for line in out["ocr_lines"]] == [0] * 6 + [1] * 6
    assert set(out["fields"]) == set(app_contract.FIELD_KEYS)
    assert out["fields"]["batch_number"]["value"] == "0725"  # leading zero kept
    assert fresh_engine.calls == 2


def test_ocr_engine_created_once(monkeypatch):
    created = []
    monkeypatch.setattr(app_api, "_create_engine", lambda: created.append(1) or FakeEngine())
    app_api.extract_images([IMG])
    app_api.extract_images([IMG])
    assert created == [1]


@pytest.mark.parametrize("bad", [[], [IMG] * 5, ["not-an-image"], IMG])
def test_invalid_image_input(bad):
    with pytest.raises(EngineError) as exc:
        app_api.extract_images(bad)
    assert exc.value.code == "INVALID_IMAGE"


def test_oversized_and_corrupt_images_are_invalid(monkeypatch, tmp_path):
    monkeypatch.setattr(app_api, "MAX_IMAGE_PIXELS", 100)
    with pytest.raises(EngineError) as exc:
        app_api.extract_images([IMG])
    assert exc.value.code == "INVALID_IMAGE"
    monkeypatch.undo()
    path = tmp_path / "cut.jpg"
    Image.effect_noise((200, 200), 64).convert("RGB").save(path, "JPEG")
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 2])  # header intact, pixel data truncated
    with pytest.raises(EngineError) as exc:
        app_api.extract_images([Image.open(path)])
    assert exc.value.code == "INVALID_IMAGE"


def test_unknown_variant_is_value_error():
    with pytest.raises(ValueError):
        app_api.extract_images([IMG], variant="sepia")


def test_ocr_runtime_failure_is_ocr_failed(monkeypatch):
    monkeypatch.setattr(app_api, "_create_engine", lambda: FakeEngine(fail=True))
    with pytest.raises(EngineError) as exc:
        app_api.extract_images([IMG])
    assert exc.value.code == "OCR_FAILED"


def test_engine_init_failure_is_artifacts_missing(monkeypatch):
    def boom():
        raise RuntimeError("Install OCR dependencies")
    monkeypatch.setattr(app_api, "_create_engine", boom)
    with pytest.raises(EngineError) as exc:
        app_api.extract_images([IMG])
    assert exc.value.code == "ARTIFACTS_MISSING"


# --------------------------------------------------------------------------- decide: rule 5 and M2


def test_matched_needs_user_confirmations(fields, ds):
    d = run(fields, ds, confirmations=ALL)
    assert (d["status"], d["reason"]) == ("MATCHED", "EXACT_IDENTITY_BATCH_SCOPE")
    assert d["evidence"][0]["batch_number"] == "0725"
    assert d["dataset_version"] == "fixture-1" and d["input_source"] == "OCR"
    assert set(app_contract.DECISION_KEYS) <= set(d)


def test_corrections_never_turn_flags_on(fields, ds):
    """to_query sets identity/batch flags from corrections; decide must discard them."""
    d = run(fields, ds, lot="0725", product="SẢN PHẨM MẪU A", confirmations={"scope_verified": True})
    assert d["status"] == "UNCERTAIN" and d["reason"] == "VERIFY_OCR_IDENTITY_AND_BATCH"
    assert run(fields, ds, lot="0725", product="SẢN PHẨM MẪU A")["status"] != "MATCHED"


@pytest.mark.parametrize("value", ["True", 1, "on", None])
def test_only_bool_true_counts_as_confirmed(fields, ds, value):
    d = run(fields, ds, confirmations=dict.fromkeys(ALL, value))
    assert d["status"] == "UNCERTAIN"


def test_manual_input_needs_only_scope(fields, ds):
    scope = {"scope_verified": True}
    assert run(fields, ds, confirmations=scope, input_source="MANUAL")["status"] == "MATCHED"
    assert run(fields, ds, confirmations=scope, input_source="OCR")["status"] == "UNCERTAIN"


def test_unknown_input_source_is_value_error(fields, ds):
    with pytest.raises(ValueError):
        run(fields, ds, confirmations=ALL, input_source="API")


@pytest.mark.parametrize("product,lot,status,reason", [
    (None, "0725", "MATCHED", "EXACT_IDENTITY_BATCH_SCOPE"),
    # v0.8: a confirmed look-alike lot no longer hides the recalled 0725 (UNCERTAIN with the candidate).
    (None, "O725", "UNCERTAIN", "NEAR_CANDIDATES_VERIFY"),
    (None, "", "UNCERTAIN", "MISSING_BATCH"),
    ("BÁNH QUY MẪU B", "0001", "MATCHED", "EXACT_IDENTITY_BATCH_SCOPE"),
    ("SỮA BỘT MẪU C", "0042", "UNCERTAIN", "SOURCE_REVIEW_REQUIRED"),
    ("NƯỚC TƯƠNG MẪU D", "", "MATCHED", "ALL_BATCHES_SCOPE_VERIFIED"),
    ("KẸO DẺO MẪU E", "", "UNCERTAIN", "CONDITIONAL_SCOPE_REVIEW"),
])
def test_same_decisions_as_mock_on_dataset_min(fields, ds, product, lot, status, reason):
    real = run(fields, ds, lot=lot, product=product, confirmations=ALL)
    mock = app_contract.decide_with_scope_answer(
        app_api_mock.decide, fields, {"batch_number": lot, **({"product_name": product} if product else {})}, ALL, ds)
    assert (real["status"], real["reason"]) == (status, reason)
    assert (mock["status"], mock["reason"]) == (status, reason)
    assert [e["record_id"] for e in real["evidence"]] == [e["record_id"] for e in mock["evidence"]]
    assert "mock" not in real


def test_near_lot_unconfirmed_is_uncertain_with_candidate(fields, ds):
    d = run(fields, ds, lot="O725")
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
    assert [c["batch_number"] for c in d["candidates"]] == ["0725"]


# --------------------------------------------------------------------------- Review guard (KI-01)


def test_review_all_batches_never_matched(fields, ds):
    row = ds["review"][0]
    row.update(recall_scope="ALL_BATCHES", batch_number="", batch_key="")
    ds["version"] = "fixture-review-all"
    query_name = row["product_name"]
    raw = RecallMatcher(ds["clean"], ds["review"], ds["supplement"]).match(
        {"product_name": query_name, "batch_number": "", "market": "VN", "input_source": "OCR", **ALL}, "M2")
    assert raw["status"] == "MATCHED"  # KI-01: the DSC matcher alone would match
    d = run(fields, ds, product=query_name, lot="", confirmations=ALL)
    assert (d["status"], d["reason"]) == ("UNCERTAIN", "SOURCE_REVIEW_REQUIRED")
    assert [e["record_id"] for e in d["evidence"]] == [row["record_id"]]


# --------------------------------------------------------------------------- Dataset errors and cache


def test_empty_dataset_is_engine_error(fields):
    empty = {"clean": [], "review": [], "supplement": [], "version": "empty#0"}
    with pytest.raises(EngineError) as exc:
        run(fields, empty, confirmations=ALL)
    assert exc.value.code == "DATASET_EMPTY"


@pytest.mark.parametrize("breakage", ["missing_group", "int_value", "extra_key", "no_version", "dup_id"])
def test_invalid_dataset_is_engine_error_never_not_matched(fields, ds, breakage):
    ds["version"] = f"broken-{breakage}"
    if breakage == "missing_group":
        del ds["supplement"]
    elif breakage == "int_value":
        ds["clean"][0]["batch_number"] = 725
    elif breakage == "extra_key":
        ds["clean"][0]["django_id"] = "1"
    elif breakage == "no_version":
        ds["version"] = ""
    else:
        ds["clean"][1]["record_id"] = ds["clean"][0]["record_id"]
    with pytest.raises(EngineError) as exc:
        run(fields, ds, confirmations=ALL)
    assert exc.value.code == "DATASET_INVALID"


def test_dataset_load_failed_comes_from_adapter(tmp_path):
    from src.modeling.csv_dataset import load_recall_dataset_from_csv

    with pytest.raises(EngineError) as exc:
        load_recall_dataset_from_csv(tmp_path)
    assert exc.value.code == "DATASET_LOAD_FAILED"


def test_validated_and_built_once_per_version(monkeypatch, fields, ds):
    calls = []
    real_validate = app_api.validate_dataset
    monkeypatch.setattr(app_api, "validate_dataset", lambda d: calls.append(d["version"]) or real_validate(d))
    run(fields, ds, confirmations=ALL)
    run(fields, ds, confirmations=ALL)
    assert calls == ["fixture-1"]
    ds2 = copy.deepcopy(ds)
    ds2["version"] = "fixture-2"
    ds2["clean"] = [r for r in ds2["clean"] if r["batch_number"] != "0725"]
    d = run(fields, ds2, confirmations=ALL)
    assert calls == ["fixture-1", "fixture-2"]
    assert d["status"] != "MATCHED" and d["dataset_version"] == "fixture-2"


# --------------------------------------------------------------------------- Regression: analyze_images


@pytest.mark.parametrize("corrections,scope,same_candidates", [
    (None, False, True),
    ({"product_name": "SẢN PHẨM MẪU A", "batch_number": "0725"}, True, True),
    # v0.8 (contract 4.8): the DSC pipeline says NOT_MATCHED VERIFIED_LOT_ABSENT for a confirmed "O725"; the app
    # keeps the recalled 0725 as a candidate and says UNCERTAIN. This is the documented difference.
    ({"product_name": "SẢN PHẨM MẪU A", "batch_number": "O725"}, True, False),
])
def test_analyze_images_unchanged(fresh_engine, ds, corrections, scope, same_candidates):
    """Old pipeline (flags from corrections) == new wrapper given the same flags as confirmations."""
    matcher = RecallMatcher(ds["clean"], ds["review"], ds["supplement"])
    old = analyze_images(FakeEngine(), matcher, [IMG], "original", corrections, scope)
    new = app_api.extract_images([IMG])
    assert new["ocr_lines"] == old["ocr_lines"] and new["fields"] == old["fields"]
    confirmations = {k: bool(old["query"][k]) for k in app_contract.CONFIRMATION_KEYS}
    d = app_contract.decide_with_scope_answer(app_api.decide, new["fields"], corrections, confirmations, ds) \
        if confirmations["scope_verified"] else app_api.decide(new["fields"], corrections, confirmations, ds)
    if same_candidates:
        for key in ("status", "evidence", "snapshot"):
            assert d[key] == old["decision"][key], key
        # v0.8: the app asks for name and lot before scope; the DSC pipeline asks for scope first.
        expected = {"VERIFY_NOTICE_SCOPE": "VERIFY_OCR_IDENTITY_AND_BATCH"} if not scope else {}
        assert d["reason"] == expected.get(old["decision"]["reason"], old["decision"]["reason"])
        assert d["candidates"] == old["decision"]["candidates"]
    else:
        assert (old["decision"]["status"], old["decision"]["reason"]) == ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
        assert (d["status"], d["reason"]) == ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
        assert [c["batch_number"] for c in d["candidates"]] == ["0725"] == [c["batch_number"] for c in old["decision"]["candidates"]]
