"""CSV adapter for `load_recall_dataset()` (docs/APP_INTEGRATION.md section 5, T2.05).

Reads the DSC snapshot in `data/processed/` without changing it. No Django import:
the data directory comes from the argument, else `RECALLLENS_DATA_DIR`, else
`<repo>/data/processed`.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

from src.modeling.app_contract import DATASET_GROUPS, EngineError
from src.modeling.matching import SNAPSHOT
from src.utils.data_utils import read_csv

__all__ = ["FILES", "VERSION", "load_recall_dataset", "load_recall_dataset_from_csv"]

FILES = {
    "clean": "recall_batch_clean.csv",
    "review": "recall_batch_review.csv",
    "supplement": "recall_supplement.csv",
}
# The snapshot date is the one the DSC engine already uses; never a new one.
VERSION = f"csv-{SNAPSHOT}"

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LOCK = threading.Lock()
_CACHE: dict[tuple, dict[str, list[dict]]] = {}


def _default_dir() -> Path:
    raw = os.environ.get("RECALLLENS_DATA_DIR", "").strip()
    if not raw:
        return _REPO_ROOT / "data" / "processed"
    path = Path(raw)
    return path if path.is_absolute() else _REPO_ROOT / path


def _read_groups(paths: dict[str, Path]) -> dict[str, list[dict]]:
    groups = {}
    for group, path in paths.items():
        try:
            frame = read_csv(path)  # dtype=str, keep_default_na=False: "0001" stays "0001"
        except (OSError, ValueError) as exc:  # missing file, unreadable or malformed CSV
            raise EngineError("DATASET_LOAD_FAILED", f"không đọc được {path.name}: {exc}") from exc
        groups[group] = frame.to_dict("records")
    return groups


def load_recall_dataset_from_csv(data_dir: str | Path) -> dict:
    """Load the three snapshot CSVs.

    Input: directory holding recall_batch_clean.csv, recall_batch_review.csv,
    recall_supplement.csv.
    Output: {"clean", "review", "supplement": list[dict[str, str]], "version": "csv-<snapshot>"};
    each dict keeps the CSV header as keys. Raises EngineError("DATASET_LOAD_FAILED")
    when a file cannot be read. Contract checks (62 keys, str values) are done by
    `decide` through `validate_dataset`.
    """
    folder = Path(data_dir)
    paths = {g: folder / FILES[g] for g in DATASET_GROUPS}
    try:
        stamp = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in paths.values())
    except OSError as exc:
        raise EngineError("DATASET_LOAD_FAILED", f"thiếu tệp dữ liệu trong {folder}: {exc}") from exc
    with _LOCK:
        groups = _CACHE.get(stamp)
        if groups is None:
            groups = _read_groups(paths)
            _CACHE.clear()
            _CACHE[stamp] = groups
    # Fresh dicts per call, so a caller cannot change the cached snapshot.
    return {**{g: [dict(row) for row in groups[g]] for g in DATASET_GROUPS}, "version": VERSION}


def load_recall_dataset(data_dir: str | Path | None = None) -> dict:
    """Same output as `load_recall_dataset_from_csv`; directory defaults as in the module docstring."""
    return load_recall_dataset_from_csv(data_dir if data_dir is not None else _default_dir())
