"""Compare `extraction.extract` (DSC) with `extraction.extract_app` (web app) on stored OCR lines (T2.06).

Input: `artifacts/metrics/{ocr_smoke_10,ocr}/ocr_lines.jsonl` (read-only). Output (new folder, never a DSC
artifact): `extraction_diff.csv` (one row per field that differs) and `summary.json` (counts only). This is a
behaviour diff, not an accuracy measurement: the stored lines have no verified ground truth.

    python -m src.evaluation.extraction_diff --out artifacts/metrics/extraction_app_v1
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from src.modeling.extraction import extract, extract_app

SOURCES = ("ocr_smoke_10", "ocr")
DSC_FOLDERS = SOURCES + ("matching", "recall", "vifoodlabel")
FIELDS = ["source", "sample_id", "variant", "field", "dsc_state", "dsc_value", "app_state", "app_value",
          "app_candidates", "dsc_suggestions", "app_suggestions"]


def diff(root: Path, old=extract, new=extract_app) -> tuple[list[dict], int]:
    """Rows where state/value, candidates or product-name suggestions differ; number of OCR runs read."""
    rows, total = [], 0
    for src in SOURCES:
        with open(root / "artifacts" / "metrics" / src / "ocr_lines.jsonl", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                total += 1
                a, b = old(r["lines"]), new(r["lines"])
                for k in a:
                    sug = k == "product_name"
                    same = ((a[k]["state"], a[k]["value"], a[k]["candidates"]) ==
                            (b[k]["state"], b[k]["value"], b[k]["candidates"]))
                    if not same or (sug and a[k].get("suggestions") != b[k].get("suggestions")):
                        rows.append({"source": src, "sample_id": r["sample_id"], "variant": r["variant"],
                                     "field": k, "dsc_state": a[k]["state"], "dsc_value": a[k]["value"],
                                     "app_state": b[k]["state"], "app_value": b[k]["value"],
                                     "app_candidates": "|".join(c["value"] for c in b[k]["candidates"]),
                                     "dsc_suggestions": "|".join(a[k].get("suggestions", [])) if sug else "",
                                     "app_suggestions": "|".join(b[k].get("suggestions", [])) if sug else ""})
    return rows, total


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", required=True, help="new output folder (must not be a DSC artifact folder)")
    args = p.parse_args(argv)
    out = Path(args.out)
    if out.resolve().name in DSC_FOLDERS:
        sys.exit("refusing to write into a DSC artifact folder")
    rows, total = diff(Path.cwd())
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "extraction_diff.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    counts = Counter(f"{r['field']}:{r['dsc_state']}->{r['app_state']}" for r in rows)
    summary = {"compared": "extraction.extract (DSC) vs extraction.extract_app (app)", "ocr_runs": total,
               "changed_field_rows": len(rows), "by_field_transition": dict(sorted(counts.items())),
               "app_value_became_available": sum(r["app_state"] == "AVAILABLE" != r["dsc_state"] for r in rows),
               "note": "Behaviour diff on stored OCR lines; not an accuracy measurement."}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
