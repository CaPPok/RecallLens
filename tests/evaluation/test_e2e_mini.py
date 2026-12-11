"""T2.08: `src/evaluation/e2e_mini.py` on synthetic images with a fake OCR engine (no model, no real photos)."""
import csv
import json

import pytest
from PIL import Image

from src.evaluation import e2e_mini
from src.modeling import app_api

# Image width -> OCR lines returned by the fake engine.
OCR = {
    41: ["Tên sản phẩm: Nestlé NAN INFINIPRO A2 1 400g", "Số lô: 51240017A1", "HSD: 24/04/2027"],
    42: ["Só lô: 0001", "NSX: 01/02/2026"],
    43: ["Số lô: O725", "Michi viên khớp 1500 Extra"],
}
COLUMNS = ["image_filename", "product_name", "batch_number", "manufacture_date", "expiry_date",
           "quality", "print_type", "source_url", "notes"]   # data/eval/mini_e2e/labels_template.csv
ROWS = [
    ["a.png", "Nestlé NAN INFINIPRO A2 1 400g", "51240017A1", "", "2027-04-24", "clear", "printed", "H", ""],
    ["b.png", "", "0001", "2026-02-01", "", "blur", "inkjet", "H", ""],
    ["c.png", "Michi viên khớp 1500 Extra", "0725", "", "", "tilt", "embossed", "H", ""],
    ["missing.png", "", "123", "", "", "clear", "printed", "H", ""],
]


@pytest.fixture
def fake_engine(monkeypatch):
    class Engine:
        def recognize(self, arr):
            return [{"text": t, "confidence": 0.9, "polygon": []} for t in OCR[arr.shape[1]]]

    monkeypatch.setattr(app_api, "_ENGINE", None)
    monkeypatch.setattr(app_api, "_create_engine", Engine)
    app_api.reset_caches()
    yield
    app_api.reset_caches()


@pytest.fixture
def labels(tmp_path):
    images = tmp_path / "images"
    images.mkdir()
    for name, width in (("a.png", 41), ("b.png", 42), ("c.png", 43)):
        Image.new("RGB", (width, 20), "white").save(images / name)
    path = tmp_path / "labels.csv"
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        w.writerows(ROWS)
    return path


def _run(labels, out, *extra):
    return e2e_mini.main(["--labels", str(labels), "--out", str(out), *extra])


def test_summary_and_results(fake_engine, labels, tmp_path):
    out = tmp_path / "e2e_mini_v1"
    assert _run(labels, out) == 0
    s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    results = [json.loads(x) for x in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]
    assert (s["n"], s["n_ok"], s["n_technical_error"]) == (4, 3, 1) and len(results) == 4
    assert s["by_quality"] == {"clear": 2, "blur": 1, "tilt": 1}
    batch = s["fields"]["batch_number"]
    assert (batch["n_labelled"], batch["exact"], batch["normalised"]) == (3, 2, 2)   # O725 != 0725
    assert s["fields"]["product_name"]["n_labelled"] == 2 and s["fields"]["product_name"]["exact"] == 1
    assert s["fields"]["expiry_date"]["exact"] == 1 and s["fields"]["manufacture_date"]["exact"] == 1
    assert s["status_accept_ocr_simulated"].get("MATCHED") == 1                       # VN-B001
    assert "MATCHED" not in s["status_no_confirmation"]
    assert set(s["status_accept_ocr_simulated"]) <= {"MATCHED", "NOT_MATCHED", "UNCERTAIN"}
    assert s["seconds_warm"]["n"] == 2 and s["seconds_cold_first_image"] is not None
    assert {c["image"] for c in s["failing_cases"]} == {"c.png", "missing.png"}
    assert s["config"]["dataset_version"] == "csv-2026-12-06" and s["config"]["variant"] == "original"
    assert len(s["config"]["labels_sha256"]) == 64 and s["preliminary"] is False
    assert s["fields"]["product_name"]["in_suggestions"] == 1          # c.png: name line unlabeled
    b = next(r for r in results if r["image"] == "b.png")
    assert b["fields"]["batch_number"] == {"gt": "0001", "pred": "0001", "state": "AVAILABLE", "exact": True,
                                           "normalised": True, "candidates": [], "in_candidates": False}
    assert next(r for r in results if r["image"] == "missing.png")["error"] == "INVALID_IMAGE"


def test_normalised_match_is_reported_separately(fake_engine, labels, tmp_path):
    rows = [r[:] for r in ROWS[:1]]
    rows[0][4] = "24/04/2027"   # date label written as printed, not ISO
    rows[0][1] = "NESTLÉ NAN INFINIPRO A2 1 400G"
    with open(labels, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([COLUMNS, *rows])
    out = tmp_path / "v"
    assert _run(labels, out) == 0
    s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    for f in ("expiry_date", "product_name"):
        assert (s["fields"][f]["exact"], s["fields"][f]["normalised"]) == (0, 1), f


def test_bad_labels_exit_2(fake_engine, labels, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("image_filename,batch_number\na.png,1\n", encoding="utf-8")
    assert _run(bad, tmp_path / "o1") == 2
    with open(bad, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([COLUMNS, ["a.png", "", "1", "", "", "sharp", "printed", "", ""]])
    assert _run(bad, tmp_path / "o2") == 2
    assert not (tmp_path / "o1").exists() and not (tmp_path / "o2").exists()


def test_refuses_to_overwrite_and_dsc_folders(fake_engine, labels, tmp_path):
    out = tmp_path / "e2e_mini_v1"
    assert _run(labels, out) == 0
    assert _run(labels, out) == 2
    assert _run(labels, out, "--overwrite") == 0
    assert _run(labels, tmp_path / "ocr_smoke_10") == 2


def test_lots_read_as_strings(labels):
    rows = e2e_mini.read_labels(labels)
    assert rows[1]["batch_number"] == "0001"


def test_preliminary_reason_recorded(fake_engine, labels, tmp_path):
    out = tmp_path / "p"
    assert _run(labels, out, "--preliminary", "T1.05 validator exit 1") == 0
    s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert s["preliminary"] is True and s["preliminary_reason"] == "T1.05 validator exit 1"
