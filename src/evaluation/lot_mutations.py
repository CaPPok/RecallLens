"""Single-character lot mutations on the clean snapshot (contract v0.8, section 4.8). No Django import.

For every clean record (SPECIFIC_BATCH) build explicit (original, mutated) lot pairs:
- look-alike swaps one position at a time: 0<->O, 1<->I, 1<->L, 5<->S, 8<->B, 2<->Z, 6<->G;
- deletion of one character;
- substitution of one digit by the next digit (0->1, ..., 9->0).
Each mutated lot is decided with the record's exact product name and the user's confirmation of the name and the
lot (what the app sends after "Xác nhận thông tin và đối chiếu"), input_source MANUAL, no scope answer.
The same pair is also run through the DSC research matcher (`matching.RecallMatcher`, all three flags True) to show
the historical behavior the app no longer follows.

Output (stdout, and --out JSON when given; never overwrites an existing file):
counts by (status, reason) for the app and the research matcher, and the pairs the app returned NOT_MATCHED.
``--detailed`` (v2 report) adds: status totals including technical errors, collisions (a mutated lot that is
another real lot, of the same product or of any clean record), whether the original record is among the returned
candidates, candidate-count statistics, the app/research transition table, and control cases (exact lot, exact lot
answered "Phù hợp", clearly different lot, wrong name, review records, conditional records).

Usage:
  python src/evaluation/lot_mutations.py --out artifacts/metrics/lot_mutations_v08/lot_mutations_v1.json
  python src/evaluation/lot_mutations.py --detailed --out artifacts/metrics/lot_mutations_v08/lot_mutations_v2.json
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.evaluation.equivalence import empty_fields  # noqa: E402
from src.modeling import app_api, csv_dataset  # noqa: E402
from src.modeling.app_contract import (APP_CANDIDATE_LIMIT, CONFIRMATION_KEYS, EngineError,  # noqa: E402
                                       decide_with_scope_answer)
from src.modeling.matching import RecallMatcher  # noqa: E402
from src.modeling.pipeline import to_query  # noqa: E402

LOOK_ALIKE = {"0": "O", "O": "0", "1": "I", "I": "1", "L": "1", "5": "S", "S": "5", "8": "B", "B": "8",
              "2": "Z", "Z": "2", "6": "G", "G": "6"}
CONFIRMED = {"identity_verified": True, "batch_verified": True}


def mutations(lot: str) -> list[tuple[str, str]]:
    """All single-character mutations of `lot` as (kind, mutated); duplicates and the original are dropped."""
    out: list[tuple[str, str]] = []
    for i, ch in enumerate(lot):
        swap = LOOK_ALIKE.get(ch.upper())
        if swap:
            out.append(("look_alike", lot[:i] + swap + lot[i + 1:]))
        if len(lot) > 1:
            out.append(("deletion", lot[:i] + lot[i + 1:]))
        if ch.isdigit():
            out.append(("digit_substitution", lot[:i] + str((int(ch) + 1) % 10) + lot[i + 1:]))
    seen, unique = {lot}, []
    for kind, value in out:
        if value not in seen:
            seen.add(value)
            unique.append((kind, value))
    return unique


def run(dataset: dict) -> dict:
    """Decide every pair with the app (v0.8) and the research matcher. Output: summary dict (JSON-safe)."""
    research = RecallMatcher(dataset["clean"], dataset["review"], dataset["supplement"])
    app, old, by_kind = Counter(), Counter(), Counter()
    app_not_matched, pairs = [], 0
    for row in dataset["clean"]:
        for kind, mutated in mutations(row["batch_number"]):
            pairs += 1
            corrections = {"product_name": row["product_name"], "batch_number": mutated}
            d = app_api.decide(empty_fields(), corrections, CONFIRMED, dataset, input_source="MANUAL")
            key = f'{d["status"]}/{d["reason"]}'
            app[key] += 1
            by_kind[f"{kind}:{key}"] += 1
            if d["status"] == "NOT_MATCHED":
                app_not_matched.append({"record_id": row["record_id"], "original": row["batch_number"],
                                        "mutated": mutated, "kind": kind, "reason": d["reason"]})
            query = to_query(empty_fields(), corrections, False)
            query.update({k: True for k in CONFIRMATION_KEYS}, input_source="MANUAL")
            r = research.match(query, "M2")
            old[f'{r["status"]}/{r["reason"]}'] += 1
    return {"dataset_version": dataset["version"], "clean_records": len(dataset["clean"]), "pairs": pairs,
            "app_v08": dict(sorted(app.items())), "app_v08_by_kind": dict(sorted(by_kind.items())),
            "research_m2_all_flags": dict(sorted(old.items())), "app_not_matched_pairs": app_not_matched}


def _decide(dataset: dict, name: str, lot: str, answer: str | None = None) -> dict:
    """One app decision (name + lot confirmed, MANUAL); ``answer`` replays the scope question. Errors -> ERROR."""
    corrections = {"product_name": name, "batch_number": lot}
    try:
        if answer is None:
            return app_api.decide(empty_fields(), corrections, CONFIRMED, dataset, input_source="MANUAL")
        return decide_with_scope_answer(app_api.decide, empty_fields(), corrections, CONFIRMED, dataset, answer,
                                        input_source="MANUAL")
    except EngineError as exc:  # technical failure: counted separately, never a decision
        return {"status": "ERROR", "reason": exc.code, "evidence": [], "candidates": []}


def _ids(items: list) -> list[str]:
    return [str(x.get("record_id", "")) for x in items or []]


def _key(d: dict) -> str:
    return f'{d["status"]}/{d["reason"]}'


def _research(research: RecallMatcher, name: str, lot: str) -> dict:
    query = to_query(empty_fields(), {"product_name": name, "batch_number": lot}, False)
    query.update({k: True for k in CONFIRMATION_KEYS}, input_source="MANUAL")
    return research.match(query, "M2")


def run_detailed(dataset: dict) -> dict:
    """v2 report: totals, collisions, original-in-candidates, candidate counts, transitions, controls."""
    research = RecallMatcher(dataset["clean"], dataset["review"], dataset["supplement"])
    clean = dataset["clean"]
    lots_by_product: dict[str, set[str]] = {}
    all_lots: set[str] = set()
    for r in clean:
        lots_by_product.setdefault(r["product_name"], set()).add(r["batch_number"].casefold())
        all_lots.add(r["batch_number"].casefold())
    status, reason, by_kind, transitions = Counter(), Counter(), Counter(), Counter()
    collision = {"same_product": Counter(), "other_product_only": Counter()}
    origin_in_candidates = origin_in_evidence = 0
    cand_counts: list[int] = []
    unique_pairs: set[tuple[str, str]] = set()
    pairs = 0
    for row in clean:
        name, original = row["product_name"], row["batch_number"]
        for kind, mutated in mutations(original):
            pairs += 1
            unique_pairs.add((name, mutated))
            d = _decide(dataset, name, mutated)
            status[d["status"]] += 1
            reason[_key(d)] += 1
            by_kind[f'{kind}:{d["status"]}'] += 1
            transitions[f'{_research(research, name, mutated)["status"]} -> {d["status"]}'] += 1
            cands = _ids(d.get("candidates"))
            cand_counts.append(len(cands))
            origin_in_candidates += row["record_id"] in cands
            origin_in_evidence += row["record_id"] in _ids(d.get("evidence"))
            m = mutated.casefold()
            if m in lots_by_product.get(name, set()) - {original.casefold()}:
                collision["same_product"][_key(d)] += 1
            elif m in all_lots:
                collision["other_product_only"][_key(d)] += 1
    cand_counts.sort()

    def tally(cases) -> dict:
        return dict(sorted(Counter(_key(d) for d in cases).items()))

    absent = "ZQ" + "9" * 7  # no clean/review/supplement lot is one edit or one look-alike shape away (checked below)
    controls = {
        "exact_lot_no_scope_answer": tally(_decide(dataset, r["product_name"], r["batch_number"]) for r in clean),
        "exact_lot_answer_applies": tally(_decide(dataset, r["product_name"], r["batch_number"], "APPLIES")
                                          for r in clean),
        "exact_lot_answer_not_applicable": tally(_decide(dataset, r["product_name"], r["batch_number"],
                                                         "NOT_APPLICABLE") for r in clean),
        f"clearly_different_lot_{absent}": tally(_decide(dataset, r["product_name"], absent) for r in clean),
        "wrong_name_original_lot": tally(_decide(dataset, "SẢN PHẨM KHÔNG CÓ TRONG DỮ LIỆU KIỂM THỬ",
                                                 r["batch_number"]) for r in clean),
        "review_records_answer_applies": tally(_decide(dataset, r["product_name"], r["batch_number"], "APPLIES")
                                               for r in dataset["review"]),
        "supplement_records_answer_applies": {
            scope: tally(_decide(dataset, r["product_name"], r["batch_number"], "APPLIES")
                         for r in dataset["supplement"] if r["recall_scope"] == scope)
            for scope in sorted({r["recall_scope"] for r in dataset["supplement"]})},
    }
    return {
        "dataset_version": dataset["version"], "clean_records": len(clean),
        "method": {
            "mutations": "per clean record: look-alike swap at each position (0/O, 1/I, 1/L, 5/S, 8/B, 2/Z, 6/G), "
                         "deletion of each character, each digit +1 mod 10",
            "deduplication": "within one record only (mutated != original, no repeated value); the same "
                             "(product, mutated lot) can recur across records of the same product",
            "input": "exact product name of the record, name and lot confirmed, MANUAL, no scope answer",
            "candidate_limit": APP_CANDIDATE_LIMIT,
            "research": "matching.RecallMatcher M2 with identity, batch and scope flags all True",
        },
        "pairs": pairs, "unique_product_lot_pairs": len(unique_pairs),
        "app_status": dict(sorted(status.items())), "app_status_reason": dict(sorted(reason.items())),
        "app_status_by_kind": dict(sorted(by_kind.items())),
        "research_to_app_status": dict(sorted(transitions.items())),
        "collisions": {k: dict(sorted(v.items())) for k, v in collision.items()},
        "original_record_in_candidates": origin_in_candidates,
        "original_record_in_evidence": origin_in_evidence,
        "candidate_count": {"min": cand_counts[0], "median": cand_counts[len(cand_counts) // 2],
                            "max": cand_counts[-1], "at_limit": sum(c >= APP_CANDIDATE_LIMIT for c in cand_counts),
                            "zero": sum(c == 0 for c in cand_counts)},
        "controls": controls,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="new JSON file to write (refuses to overwrite)")
    parser.add_argument("--detailed", action="store_true", help="v2 report with collisions and controls")
    args = parser.parse_args(argv)
    if args.out and args.out.exists():
        print(f"refusing to overwrite {args.out}", file=sys.stderr)
        return 2
    app_api.reset_caches()
    dataset = csv_dataset.load_recall_dataset()
    summary = run_detailed(dataset) if args.detailed else run(dataset)
    text = json.dumps(summary, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        if args.out.exists():
            print(f"refusing to overwrite {args.out}", file=sys.stderr)
            return 2
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
