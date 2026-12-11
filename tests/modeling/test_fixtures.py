"""T2.03: engine fixtures follow docs/APP_INTEGRATION.md (contract v0.3; v0.8 adds the scope-step fixtures)."""
import importlib.util
import json
from pathlib import Path

import pytest

from src.modeling.app_contract import (CANDIDATE_EXTRA_KEYS, DATASET_COLUMNS, DATASET_GROUPS,
                                       DECISION_KEYS, ERROR_CODES, EVIDENCE_KEYS, FIELD_KEYS,
                                       FIELD_STATES, INPUT_SOURCES, REASONS, STATUSES,
                                       validate_dataset)
from src.utils.data_utils import read_csv

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "engine"
DECISIONS = {
    "decision_matched": ("MATCHED", "EXACT_IDENTITY_BATCH_SCOPE"),
    "decision_not_matched": ("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT"),
    "decision_uncertain_0725_o725": ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY"),
    "decision_uncertain_lot_only": ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY"),
    "decision_uncertain_missing_batch": ("UNCERTAIN", "MISSING_BATCH"),
    "decision_uncertain_review_record": ("UNCERTAIN", "SOURCE_REVIEW_REQUIRED"),
    "decision_uncertain_conditional": ("UNCERTAIN", "CONDITIONAL_SCOPE_REVIEW"),
    # v0.8 (contract 4.8)
    "decision_uncertain_o725_confirmed": ("UNCERTAIN", "NEAR_CANDIDATES_VERIFY"),
    "decision_uncertain_scope_question": ("UNCERTAIN", "VERIFY_NOTICE_SCOPE"),
    "decision_uncertain_scope_not_applicable": ("UNCERTAIN", "SCOPE_NOT_APPLICABLE"),
    "decision_uncertain_scope_undetermined": ("UNCERTAIN", "SCOPE_UNDETERMINED"),
}
ALL_FILES = [*DECISIONS, "ocr_fields_matched", "engine_error_ocr_failed", "dataset_min"]


def load(stem):
    return json.loads((FIXTURES / f"{stem}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("stem", ALL_FILES)
def test_fixture_file_exists(stem):
    assert (FIXTURES / f"{stem}.json").is_file()


@pytest.mark.parametrize("name", ["recall_batch_clean", "recall_batch_review", "recall_supplement"])
def test_contract_columns_match_processed_csv_header(name):
    header = list(read_csv(ROOT / "data" / "processed" / f"{name}.csv").columns)
    assert header == list(DATASET_COLUMNS)


@pytest.mark.parametrize("stem", DECISIONS)
def test_decision_fixture_schema(stem):
    d = load(stem)
    assert d["mock"] is True
    assert set(DECISION_KEYS) <= set(d)
    assert d["status"] in STATUSES
    assert d["reason"] in REASONS[d["status"]]
    assert (d["status"], d["reason"]) == DECISIONS[stem]
    assert d["method"] == "M2" and d["input_source"] in INPUT_SOURCES
    assert isinstance(d["dataset_version"], str) and d["dataset_version"]
    for e in d["evidence"]:
        assert tuple(e) == EVIDENCE_KEYS
        assert all(isinstance(v, str) for v in e.values())
    for c in d["candidates"]:
        assert tuple(c) == EVIDENCE_KEYS + CANDIDATE_EXTRA_KEYS
        assert isinstance(c["batch_number"], str)
        assert c["batch_edit_distance"] is None or isinstance(c["batch_edit_distance"], int)


def test_matched_fixture_keeps_leading_zero():
    assert [e["batch_number"] for e in load("decision_matched")["evidence"]] == ["0725"]


def test_review_and_conditional_fixtures_never_matched():
    assert load("decision_uncertain_review_record")["evidence"][0]["record_id"] == "VN-B-MAU-901"
    assert load("decision_uncertain_conditional")["evidence"][0]["recall_scope"] == "CONDITIONAL"


def test_ocr_fields_fixture_schema():
    out = load("ocr_fields_matched")
    assert out["mock"] is True
    for line in out["ocr_lines"]:
        assert set(line) == {"text", "confidence", "polygon", "image_index"}
    assert tuple(sorted(out["fields"])) == tuple(sorted(FIELD_KEYS))
    for f in out["fields"].values():
        assert f["state"] in FIELD_STATES and isinstance(f["value"], str) and f["source"] == "OCR"
    assert out["fields"]["batch_number"]["value"] == "0725"
    assert out["fields"]["product_name"]["value"] == "SẢN PHẨM MẪU A"


def test_engine_error_fixture():
    err = load("engine_error_ocr_failed")
    assert err == {"code": "OCR_FAILED", "message": err["message"], "mock": True}
    assert err["code"] in ERROR_CODES


def test_dataset_min_follows_contract_section_5():
    ds = load("dataset_min")
    validate_dataset(ds)  # 62 keys, str values, unique record_id, non-empty
    assert ds["version"] == "fixture-1"
    assert all(ds[g] for g in DATASET_GROUPS)
    lots = {r["batch_number"] for r in ds["clean"]}
    assert {"0725", "0001"} <= lots
    assert {r["recall_scope"] for r in ds["supplement"]} == {"ALL_BATCHES", "CONDITIONAL"}
    assert all(r["batch_key"] == "" for r in ds["supplement"])


def test_fixture_data_is_clearly_fake():
    ds = load("dataset_min")
    for r in (r for g in DATASET_GROUPS for r in ds[g]):
        assert "MẪU" in r["product_name"]
        assert r["document_number"].startswith("VB-MẪU-")
        assert ".invalid/" in r["source_url"]


def test_fixtures_in_sync_with_mock():
    spec = importlib.util.spec_from_file_location("gen_fixtures", FIXTURES / "generate.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    built = json.loads(json.dumps(gen.build(), ensure_ascii=False))
    assert set(built) == set(ALL_FILES)
    for stem, content in built.items():
        assert content == load(stem), f"{stem}.json lệch mock: chạy tests/fixtures/engine/generate.py"
