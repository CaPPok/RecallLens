"""T2.07 / contract 8.4: CSV-DB equivalence of `decide` (separate from wrapper behaviour tests).

Same engine, same cases (1,800 benchmark `test` cases + review, supplement ALL_BATCHES/CONDITIONAL
and missing-flag cases), datasets from the CSV adapter and from the DB adapter after importing the
real snapshot. Accepted only with 0 mismatches on status, reason, evidence ids and candidate ids.
"""
import os

import pytest
from django.core.management import call_command

from recalls.repository import clear_dataset_cache, load_recall_dataset
from src.evaluation.equivalence import build_cases, compare
from src.modeling import app_api, csv_dataset


@pytest.mark.django_db
def test_csv_and_db_give_identical_decisions():
    with open(os.devnull, "w") as sink:
        call_command("import_recalls", "--json", stdout=sink)
    clear_dataset_cache()
    app_api.reset_caches()
    csv_ds, db_ds = csv_dataset.load_recall_dataset(), load_recall_dataset()
    cases = build_cases(csv_ds)
    assert len([c for c in cases if c["source"] == "benchmark_test"]) == 1800
    rows, summary = compare(cases, csv_ds, db_ds)
    assert summary["mismatches"] == 0, summary["mismatch_case_ids"][:20]
    assert summary["review_cases_matched"] == 0
    assert {"MATCHED", "NOT_MATCHED", "UNCERTAIN"} <= set(summary["db_status_by_source"]["benchmark_test"])
    app_api.reset_caches()
