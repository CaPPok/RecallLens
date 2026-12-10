"""T2.05: contract test 8.1 on the CSV adapter (docs/APP_INTEGRATION.md section 5).

`assert_dataset_contract` takes any dict returned by a `load_recall_dataset()` adapter,
so T2.07 can run the same checks on the DB adapter.
"""
import csv
from collections import Counter
from pathlib import Path

import pytest

from src.modeling import csv_dataset
from src.modeling.app_contract import DATASET_COLUMNS, DATASET_GROUPS, EngineError, validate_dataset

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
SNAPSHOT_ROWS = {"clean": 227, "review": 11, "supplement": 48}
LEADING_ZERO = {"clean": 170, "review": 7}
DERIVED = [c for c in DATASET_COLUMNS if c.endswith("_key") or c.endswith("_norm")]


def _raw_csv(group: str) -> dict[str, dict]:
    """Rows read with the stdlib csv module, independent of the adapter (all values str)."""
    with (PROCESSED / csv_dataset.FILES[group]).open(encoding="utf-8-sig", newline="") as f:
        return {row["record_id"]: row for row in csv.DictReader(f)}


def assert_dataset_contract(ds: dict) -> None:
    """Contract section 5 on one dataset dict, against the 06/12/2026 snapshot."""
    assert set(ds) == {*DATASET_GROUPS, "version"}
    validate_dataset(ds)  # 62 keys, str values, record_id unique within and across groups
    seen = set()
    for group in DATASET_GROUPS:
        rows = ds[group]
        assert len(rows) == SNAPSHOT_ROWS[group], group
        for row in rows:
            assert list(row) == list(DATASET_COLUMNS) or set(row) == set(DATASET_COLUMNS)
            assert all(isinstance(v, str) for v in row.values())
            assert row["record_id"] not in seen
            seen.add(row["record_id"])
        raw = _raw_csv(group)
        for row in rows:
            source = raw[row["record_id"]]
            assert {c: row[c] for c in DERIVED} == {c: source[c] for c in DERIVED}
            assert row["batch_number"] == source["batch_number"]
    for group, expected in LEADING_ZERO.items():
        assert sum(r["batch_number"].startswith("0") for r in ds[group]) == expected
    for group in ("clean", "review"):
        assert {r["recall_scope"] for r in ds[group]} == {"SPECIFIC_BATCH"}
    assert Counter(r["recall_scope"] for r in ds["supplement"]) == {"ALL_BATCHES": 47, "CONDITIONAL": 1}
    assert {r["batch_key"] for r in ds["supplement"]} == {""}


@pytest.fixture
def ds():
    return csv_dataset.load_recall_dataset_from_csv(PROCESSED)


def test_csv_adapter_meets_contract(ds):
    assert_dataset_contract(ds)


def test_csv_version_uses_existing_snapshot(ds):
    assert ds["version"] == "csv-2026-12-06" == csv_dataset.VERSION


def test_leading_zero_lot_kept_as_string(ds):
    lots = {r["batch_number"] for r in ds["clean"]}
    assert "0725" in lots and "725" not in lots


def test_default_dir_and_env_override(monkeypatch, tmp_path):
    monkeypatch.delenv("RECALLLENS_DATA_DIR", raising=False)
    assert len(csv_dataset.load_recall_dataset()["clean"]) == 227
    monkeypatch.setenv("RECALLLENS_DATA_DIR", str(tmp_path))
    with pytest.raises(EngineError) as exc:
        csv_dataset.load_recall_dataset()
    assert exc.value.code == "DATASET_LOAD_FAILED"


def test_missing_or_broken_file_is_dataset_load_failed(tmp_path):
    with pytest.raises(EngineError) as exc:
        csv_dataset.load_recall_dataset_from_csv(tmp_path / "khong-co")
    assert exc.value.code == "DATASET_LOAD_FAILED"
    for group, name in csv_dataset.FILES.items():
        (tmp_path / name).write_bytes(b"" if group == "review" else b"record_id\nVN-X\n")
    with pytest.raises(EngineError) as exc:
        csv_dataset.load_recall_dataset_from_csv(tmp_path)
    assert exc.value.code == "DATASET_LOAD_FAILED"


def test_caller_cannot_change_cached_snapshot(ds):
    ds["clean"][0]["batch_number"] = "SUA"
    ds["clean"].clear()
    again = csv_dataset.load_recall_dataset_from_csv(PROCESSED)
    assert len(again["clean"]) == 227 and again["clean"][0]["batch_number"] != "SUA"
