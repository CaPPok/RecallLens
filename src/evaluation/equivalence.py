"""CSV-DB equivalence of `app_api.decide` (contract section 8.4, T2.07). No Django import.

Same engine (same git SHA), same queries, two datasets: the CSV adapter and the DB adapter
(`recalls.repository.load_recall_dataset()`, passed in as a dict or exported to JSON). For
every case both sides must agree on `status`, `reason`, the set of evidence `record_id`s and
the list of candidate `record_id`s.

Cases: the 1,800 `test` rows of `data/benchmark/matching_controlled.csv` plus cases for the
branches the benchmark does not reach (review rows, supplement ALL_BATCHES with and without
scope confirmation, CONDITIONAL, missing confirmation flags).

    python app/manage.py shell -c "<export, see artifacts/README.md 2.7>"
    python -m src.evaluation.equivalence --db-json tmp/db_dataset.json --out artifacts/metrics/equivalence_csv_db_v1
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from src.modeling import app_api, csv_dataset
from src.modeling.app_contract import decide_as_user

ROOT = Path(__file__).resolve().parents[2]
BENCHMARK = ROOT / "data" / "benchmark" / "matching_controlled.csv"
FIELD_KEYS = ("product_name", "batch_number", "manufacture_date", "expiry_date", "package_size", "manufacturer")
MISSING_FLAG_SAMPLE = 30  # clean rows re-run with no / partial confirmations
DSC_FOLDERS = ("matching", "recall", "vifoodlabel", "ocr", "ocr_smoke_10")


def empty_fields() -> dict:
    """Six MISSING fields; values come only through `corrections` (manual lookup)."""
    fields = {k: {"value": "", "state": "MISSING", "raw": [], "candidates": [], "source": "OCR"} for k in FIELD_KEYS}
    fields["product_name"]["suggestions"] = []
    return fields


def _case(case_id, source, values, identity, batch, scope) -> dict:
    return {"case_id": case_id, "source": source,
            "corrections": {k: v for k, v in values.items() if k in FIELD_KEYS and v},
            "confirmations": {"identity_verified": identity, "batch_verified": batch, "scope_verified": scope}}


def build_cases(csv_ds: dict, benchmark: Path = BENCHMARK) -> list[dict]:
    """Benchmark `test` split + supplementary branch cases, built from the CSV snapshot only."""
    cases = []
    with open(benchmark, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["split"] != "test":
                continue
            cases.append(_case(r["case_id"], "benchmark_test", r, bool(r["product_name"]),
                               bool(r["batch_number"]), r["scope_verified"] == "True"))
    for r in csv_ds["review"]:
        cases.append(_case(f"{r['record_id']}:review_exact", "review", r, True, True, True))
    for r in csv_ds["supplement"]:
        values = {"product_name": r["product_name"]}
        for scope in (True, False):
            cases.append(_case(f"{r['record_id']}:{r['recall_scope'].lower()}_scope_{scope}", "supplement",
                               values, True, False, scope))
    for r in csv_ds["clean"][:MISSING_FLAG_SAMPLE]:
        cases.append(_case(f"{r['record_id']}:no_flags", "missing_flags", r, False, False, False))
        cases.append(_case(f"{r['record_id']}:identity_only", "missing_flags", r, True, False, True))
    return cases


def run(cases: list[dict], dataset: dict) -> dict[str, dict]:
    """case_id -> comparable outcome of `decide` on `dataset` (MANUAL input)."""
    out = {}
    for c in cases:
        d = decide_as_user(app_api.decide, empty_fields(), c["corrections"], c["confirmations"], dataset, input_source="MANUAL")
        out[c["case_id"]] = {"status": d["status"], "reason": d["reason"],
                             "evidence": sorted(e["record_id"] for e in d["evidence"]),
                             "candidates": [e["record_id"] for e in d["candidates"]]}
    return out


def compare(cases: list[dict], csv_ds: dict, db_ds: dict) -> tuple[list[dict], dict]:
    """Rows (one per case, both outcomes) and a summary with the mismatching case_ids."""
    t0 = time.perf_counter()
    a = run(cases, csv_ds)   # all CSV cases first, then all DB cases: one matcher build per dataset
    b = run(cases, db_ds)
    rows, mismatches = [], []
    for c in cases:
        x, y = a[c["case_id"]], b[c["case_id"]]
        same = x == y
        if not same:
            mismatches.append(c["case_id"])
        rows.append({"case_id": c["case_id"], "source": c["source"], "equal": str(same),
                     "csv_status": x["status"], "csv_reason": x["reason"], "db_status": y["status"],
                     "db_reason": y["reason"], "csv_evidence": "|".join(x["evidence"]),
                     "db_evidence": "|".join(y["evidence"]), "csv_candidates": "|".join(x["candidates"]),
                     "db_candidates": "|".join(y["candidates"])})
    review_matched = sum(r["source"] == "review" and r["db_status"] == "MATCHED" for r in rows)
    summary = {"csv_version": csv_ds["version"], "db_version": db_ds["version"],
               "cases": len(cases), "cases_by_source": dict(Counter(c["source"] for c in cases)),
               "mismatches": len(mismatches), "mismatch_case_ids": mismatches,
               "db_status_by_source": {s: dict(Counter(r["db_status"] for r in rows if r["source"] == s))
                                       for s in sorted({r["source"] for r in rows})},
               "review_cases_matched": review_matched,
               "seconds": round(time.perf_counter() - t0, 2)}
    return rows, summary


def _git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              check=True, cwd=ROOT).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--db-json", required=True, help="dataset exported from recalls.repository.load_recall_dataset()")
    p.add_argument("--out", required=True, help="new output folder (never a DSC artifact folder)")
    args = p.parse_args(argv)
    out = Path(args.out)
    if out.resolve().name in DSC_FOLDERS:
        sys.exit("refusing to write into a DSC artifact folder")
    db_ds = json.loads(Path(args.db_json).read_text(encoding="utf-8"))
    csv_ds = csv_dataset.load_recall_dataset()
    cases = build_cases(csv_ds)
    rows, summary = compare(cases, csv_ds, db_ds)
    summary = {"engine_git_sha": _git_sha(), **summary}
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "cases.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "mismatch_case_ids"}, ensure_ascii=False, indent=2))
    return 0 if summary["mismatches"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
