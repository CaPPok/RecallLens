"""`src.evaluation.extraction_diff`: behaviour diff of DSC vs app extraction (T2.06)."""
import json

import pytest

from src.evaluation import extraction_diff
from src.modeling.extraction import extract


def _write_lines(root, lines):
    for src in extraction_diff.SOURCES:
        d = root / "artifacts" / "metrics" / src
        d.mkdir(parents=True)
        (d / "ocr_lines.jsonl").write_text(
            json.dumps({"sample_id": "0001", "variant": "original", "lines": lines}, ensure_ascii=False) + "\n",
            encoding="utf-8")


def test_same_function_has_no_diff(tmp_path):
    _write_lines(tmp_path, [{"text": "Só lô: 0725"}, {"text": "MÌ HẢO HẢO"}])
    assert extraction_diff.diff(tmp_path, old=extract, new=extract) == ([], 2)


def test_app_path_reports_restored_label(tmp_path):
    _write_lines(tmp_path, [{"text": "Só lô: 0725"}])
    rows, _ = extraction_diff.diff(tmp_path)
    assert {(r["field"], r["dsc_state"], r["app_state"], r["app_value"]) for r in rows} == {
        ("batch_number", "MISSING", "AVAILABLE", "0725"),
        ("product_name", "SUGGESTED", "MISSING", "")}   # DSC suggested the label line itself as a name


def test_refuses_dsc_artifact_folder(tmp_path):
    with pytest.raises(SystemExit):
        extraction_diff.main(["--out", str(tmp_path / "ocr_smoke_10")])
