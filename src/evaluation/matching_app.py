"""Measure the installed app matcher on fixed controlled text and a KI-07 name probe."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from statistics import median, quantiles
from pathlib import Path
from time import perf_counter_ns

from src.evaluation.equivalence import BENCHMARK, empty_fields
from src.modeling import app_api, csv_dataset
from src.modeling.app_contract import decide_as_user
from src.evaluation.metrics import classification


def measure(destination: Path) -> None:
    """Write one new CSV with outcomes, ranked candidate IDs and API-call latency."""
    dataset = csv_dataset.load_recall_dataset()
    with BENCHMARK.open(encoding="utf-8-sig") as stream:
        cases = list(csv.DictReader(stream))
    for row in dataset["clean"]:
        cases.append(dict(row, split="ki07", scenario="drop_last_word", truth="1",
                          case_id=row["record_id"] + ":drop_last_word", source_record_id=row["record_id"],
                          product_name=" ".join(row["product_name"].split()[:-1])))
    fields = empty_fields()
    with destination.open("x", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=("case_id", "split", "scenario", "truth", "source_record_id",
                                                    "status", "reason", "candidates", "latency_ms"))
        writer.writeheader()
        for row in cases:
            keys = ("product_name", "batch_number", "package_size", "manufacturer", "manufacture_date", "expiry_date")
            corrections = {k: row[k] for k in keys}
            flags = dict(identity_verified=False, batch_verified=False, scope_verified=row.get("scope_verified") == "True")
            if row["split"] == "ki07":
                corrections = {k: row[k] for k in ("product_name", "batch_number")}
                flags = dict.fromkeys(flags, True)
            start = perf_counter_ns()
            decision = decide_as_user(app_api.decide, fields, corrections, flags, dataset, input_source="MANUAL")
            elapsed = (perf_counter_ns() - start) / 1e6
            writer.writerow(dict({k: row[k] for k in ("case_id", "split", "scenario", "truth", "source_record_id")},
                                 status=decision["status"], reason=decision["reason"],
                                 candidates="|".join(c["record_id"] for c in decision["candidates"]),
                                 latency_ms=round(elapsed, 4)))


def compare(before: Path, after: Path, destination: Path) -> None:
    """Compare paired cases and retrieval on positives only, retaining split denominators."""
    def read(path):
        with path.open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        indexed = {row["case_id"]: row for row in rows}
        if len(indexed) != len(rows):
            raise ValueError(f"Duplicate case ID in {path}")
        return indexed

    old, new = read(before), read(after)
    if old.keys() != new.keys():
        raise ValueError("Case sets differ")
    groups = {}
    for case_id, left in old.items():
        right = new[case_id]
        if any(left[k] != right[k] for k in ("split", "scenario", "source_record_id", "truth")):
            raise ValueError(f"Unpaired observation: {case_id}")
        groups.setdefault(left["split"], []).append((left, right))
    report = {}
    for split, pairs in groups.items():
        transitions = Counter((a["truth"], a["status"], b["status"]) for a, b in pairs)
        entry = {"transitions": [{"truth": t, "from": a, "to": b, "n": n}
                                 for (t, a, b), n in sorted(transitions.items())]}
        for version, rows in zip(("before", "after"), zip(*pairs)):
            positives = [r for r in rows if r["truth"] == "1"]
            retrieved = sum(r["source_record_id"] in r["candidates"].split("|") for r in positives)
            elapsed = [float(r["latency_ms"]) for r in rows]
            entry[version] = dict(classification(rows), retrieved_positive_at_10=retrieved,
                                  positives=len(positives), latency_ms_median=median(elapsed),
                                  latency_ms_p95=quantiles(elapsed, n=100, method="inclusive")[94])
        report[split] = entry
    with destination.open("x", encoding="utf-8") as output:
        json.dump({"benchmark_sha256": hashlib.sha256(BENCHMARK.read_bytes()).hexdigest(),
                   "splits": report}, output, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()
    if args.compare:
        compare(*args.compare, args.destination)
    else:
        measure(args.destination)
