"""EV01 mini-test end to end (T2.08): real photos -> `extract_images` -> `decide`.

Input: `labels.csv` written by hand (T1.05) and the photos it names. Output (new folder, never a DSC
artifact): `results.jsonl` (one line per image) and `summary.json`. Reported as measured, with n:
- field extraction per field: exact string match of the OCR value (state AVAILABLE) against the label;
  a normalised match (case/whitespace for names and lots, parsed date for dates) is reported in
  addition only, it never changes the stored values;
- decision status in two scenarios: "accept OCR as is" (all three confirmations True: a SIMULATION
  of a user ticking everything without editing) and "no confirmation";
- time per image: the first call includes OCR engine creation (cold), the rest are warm
  (median, p95; with small n p95 is about the maximum);
- the list of failing cases.
A small sample: no claim about system accuracy.

    python src/evaluation/e2e_mini.py --labels data/eval/mini_e2e/labels.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # allow `python src/evaluation/e2e_mini.py` from the repo root
    sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from src.modeling import app_api, csv_dataset  # noqa: E402
from src.modeling.app_contract import decide_as_user
from src.modeling.app_contract import EngineError  # noqa: E402
from src.preprocessing.vifoodlabel_preprocessing import classify_date  # noqa: E402
from src.utils.data_utils import name_key, text  # noqa: E402

# Column names of data/eval/mini_e2e/labels_template.csv (T1.05). An empty label means "no verified
# ground truth" (not a negative label): that image is left out of the field's denominator.
IMAGE_COL = "image_filename"
GT = {"product_name": "product_name", "batch_number": "batch_number",
      "manufacture_date": "manufacture_date", "expiry_date": "expiry_date"}
REQUIRED = (IMAGE_COL, *GT.values(), "quality", "print_type")
QUALITY = ("clear", "blur", "tilt")
PRINT_TYPE = ("printed", "inkjet", "embossed")
ALL_TRUE = {"identity_verified": True, "batch_verified": True, "scope_verified": True}
DEFAULT_OUT = ROOT / "artifacts" / "metrics" / "e2e_mini_v1"


class LabelError(ValueError):
    """labels.csv cannot be used as is (missing column, bad value, missing image)."""


def read_labels(path: Path) -> list[dict]:
    """Rows of labels.csv, every value a str (lots keep leading zeros). Raises LabelError."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
        if missing:
            raise LabelError(f"labels.csv thiếu cột {missing}; cần {list(REQUIRED)}")
        rows = [{k: text(v) for k, v in r.items()} for r in reader]
    if not rows:
        raise LabelError("labels.csv không có dòng nào")
    seen, errors = set(), []
    for i, r in enumerate(rows, 2):
        if not r[IMAGE_COL] or r[IMAGE_COL] in seen:
            errors.append(f"dòng {i}: tên ảnh rỗng hoặc trùng ({r[IMAGE_COL]!r})")
        seen.add(r[IMAGE_COL])
        if r["quality"] not in QUALITY or r["print_type"] not in PRINT_TYPE:
            errors.append(f"dòng {i}: quality/print_type không hợp lệ ({r['quality']!r}, {r['print_type']!r})")
    if errors:
        raise LabelError("; ".join(errors))
    return rows


def _norm(field: str, value: str) -> str:
    """Normalised form used only for the additional match (never stored as a result)."""
    v = text(value)
    if field in ("manufacture_date", "expiry_date"):
        iso, state, _ = classify_date(v)
        return iso if state == "AVAILABLE" else v
    if field == "batch_number":
        return "".join(v.split()).casefold()   # O/0 and I/1 are NOT merged (rule 3)
    return name_key(v)


def _pct(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


def _timing(values: list[float]) -> dict:
    if not values:
        return {"n": 0, "median": None, "p95": None, "max": None}
    return {"n": len(values), "median": round(statistics.median(values), 3),
            "p95": round(_pct(values, 0.95), 3), "max": round(max(values), 3)}


def _git_sha() -> str:
    """Short HEAD SHA, with "-dirty" when src/ has uncommitted changes (the run used code not in that commit)."""
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                             check=True, cwd=ROOT).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "src"], capture_output=True, text=True,
                               check=True, cwd=ROOT).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return ""


def run(rows: list[dict], image_dir: Path, dataset: dict, variant: str = "original") -> list[dict]:
    """One result per labelled image. Technical errors are recorded per image, never as a decision."""
    results = []
    for r in rows:
        res = {"image": r[IMAGE_COL], "quality": r["quality"], "print_type": r["print_type"]}
        path = image_dir / r[IMAGE_COL]
        started = time.perf_counter()
        try:
            if not path.is_file():
                raise EngineError("INVALID_IMAGE", f"không thấy tệp {path.name}")
            with Image.open(path) as im:
                im.load()
                out = app_api.extract_images([im], variant=variant)
        except EngineError as exc:
            res.update(error=exc.code, error_detail=str(exc), seconds=round(time.perf_counter() - started, 3))
            results.append(res)
            continue
        res["seconds"] = round(time.perf_counter() - started, 3)
        fields = out["fields"]
        res["ocr_lines"] = [line["text"] for line in out["ocr_lines"]]
        res["fields"] = {}
        for f, col in GT.items():
            gt, pred = r[col], fields[f]["value"] if fields[f]["state"] == "AVAILABLE" else ""
            cands = [c["value"] for c in fields[f].get("candidates") or []] if fields[f]["state"] != "AVAILABLE" else []
            res["fields"][f] = {"gt": gt, "pred": pred, "state": fields[f]["state"],
                                "exact": bool(gt) and pred == gt,
                                "normalised": bool(gt) and bool(pred) and _norm(f, pred) == _norm(f, gt),
                                "candidates": cands, "in_candidates": bool(gt) and gt in cands}
        res["product_suggestions"] = fields["product_name"].get("suggestions", [])
        gt_name = _norm("product_name", r[GT["product_name"]])
        res["fields"]["product_name"]["in_suggestions"] = bool(gt_name) and any(
            _norm("product_name", x) == gt_name for x in res["product_suggestions"])
        for name, conf in (("accept_ocr_simulated", ALL_TRUE), ("no_confirmation", {})):
            d = decide_as_user(app_api.decide, fields, {}, conf, dataset, input_source="OCR")
            res[name] = {"status": d["status"], "reason": d["reason"],
                         "evidence": [e["record_id"] for e in d["evidence"]]}
        results.append(res)
    return results


def summarise(results: list[dict], dataset_version: str, variant: str, labels_sha256: str = "",
              preliminary: str = "") -> dict:
    ok = [r for r in results if "error" not in r]
    fields = {}
    for f in GT:
        labelled = [r["fields"][f] for r in ok if r["fields"][f]["gt"]]
        n = len(labelled)
        fields[f] = {"n_labelled": n,
                     "exact": sum(x["exact"] for x in labelled),
                     "exact_rate": round(sum(x["exact"] for x in labelled) / n, 4) if n else None,
                     "normalised": sum(x["normalised"] for x in labelled),
                     "normalised_rate": round(sum(x["normalised"] for x in labelled) / n, 4) if n else None,
                     "in_candidates": sum(x.get("in_candidates", False) for x in labelled),
                     "state_counts": dict(Counter(x["state"] for x in labelled))}
    names = [r["fields"]["product_name"] for r in ok if r["fields"]["product_name"]["gt"]]
    fields["product_name"]["in_suggestions"] = sum(x["in_suggestions"] for x in names)
    times = [r["seconds"] for r in ok]
    failing = [{"image": r["image"], "quality": r["quality"], "print_type": r["print_type"],
                "error": r.get("error", ""),
                "wrong_fields": [f for f, x in r.get("fields", {}).items() if x["gt"] and not x["exact"]]}
               for r in results if "error" in r or any(x["gt"] and not x["exact"] for x in r["fields"].values())]
    return {
        "preliminary": bool(preliminary), "preliminary_reason": preliminary,
        "n": len(results), "n_ok": len(ok), "n_technical_error": len(results) - len(ok),
        "by_quality": dict(Counter(r["quality"] for r in results)),
        "by_print_type": dict(Counter(r["print_type"] for r in results)),
        "fields": fields,
        "status_accept_ocr_simulated": dict(Counter(r["accept_ocr_simulated"]["status"] for r in ok)),
        "status_no_confirmation": dict(Counter(r["no_confirmation"]["status"] for r in ok)),
        "seconds_cold_first_image": times[0] if times else None,
        "seconds_warm": _timing(times[1:]),
        "failing_cases": failing,
        "config": {"engine_git_sha": _git_sha(), "ocr_model": _ocr_model(), "variant": variant,
                   "extraction": "extraction.extract_app", "dataset_version": dataset_version,
                   "labels_sha256": labels_sha256,
                   "input_source": "OCR", "python": platform.python_version(),
                   "platform": platform.platform(), "processor": platform.processor()},
        "notes": ["accept_ocr_simulated: all three confirmations True without edits, a simulation, "
                  "not observed user behaviour.",
                  "exact: OCR value == label string; normalised: reported in addition only.",
                  "in_candidates: the label is one of the field's candidates (field not AVAILABLE) that the user can "
                  "pick with one tap; not counted as extracted.",
                  "product_name.in_suggestions: the label (normalised) is one of the OCR name suggestions "
                  "the user can pick; product_name is never AVAILABLE from OCR alone (contract 3.2).",
                  "Small sample: not a system accuracy claim."],
    }


def _ocr_model() -> str:
    try:
        from src.modeling.ocr import MODEL_NAME
        return MODEL_NAME
    except ImportError:
        return ""


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--labels", required=True, type=Path)
    p.add_argument("--images", type=Path, help="image folder (default: images/ next to labels.csv)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--variant", default="original", choices=app_api.VARIANTS)
    p.add_argument("--overwrite", action="store_true", help="replace an existing run in --out")
    p.add_argument("--preliminary", default="", metavar="REASON",
                   help="mark the run as preliminary (e.g. labels not yet accepted) and record why")
    args = p.parse_args(argv)
    if args.out.resolve().name in ("matching", "recall", "vifoodlabel", "ocr", "ocr_smoke_10"):
        print("không ghi vào thư mục artifacts DSC", file=sys.stderr)
        return 2
    if (args.out / "summary.json").exists() and not args.overwrite:
        print(f"{args.out} đã có kết quả; dùng thư mục mới (v2) hoặc --overwrite", file=sys.stderr)
        return 2
    try:
        rows = read_labels(args.labels)
    except (OSError, LabelError) as exc:
        print(f"labels.csv: {exc}", file=sys.stderr)
        return 2
    dataset = csv_dataset.load_recall_dataset()
    results = run(rows, args.images or args.labels.parent / "images", dataset, args.variant)
    summary = summarise(results, dataset["version"], args.variant,
                        hashlib.sha256(args.labels.read_bytes()).hexdigest(), args.preliminary)
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "results.jsonl", "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (args.out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("failing_cases",)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
