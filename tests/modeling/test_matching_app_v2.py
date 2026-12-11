"""App-only matching regressions using real snapshot rows and isolated scope fixtures."""
from copy import deepcopy

import pytest

from src.evaluation.equivalence import empty_fields
from src.modeling import app_api, csv_dataset
from src.modeling.app_contract import decide_as_user


FLAGS = dict(identity_verified=True, batch_verified=True, scope_verified=True)


@pytest.fixture
def dataset():
    app_api.reset_caches()
    return csv_dataset.load_recall_dataset()


def decide(ds, flags=None, source="MANUAL", **values):
    row = ds["clean"][0]
    corrections = {"product_name": row["product_name"], "batch_number": row["batch_number"], **values}
    return decide_as_user(app_api.decide, empty_fields(), corrections, FLAGS if flags is None else flags, ds, input_source=source)


@pytest.mark.parametrize("expiry,reason", [
    ("24/04/2027", "EXACT_IDENTITY_BATCH_SCOPE"), ("2027-04-24", "EXACT_IDENTITY_BATCH_SCOPE"),
    ("25/04/2027", "ATTRIBUTE_CONFLICT"), ("31/02/2027", "ATTRIBUTE_CONFLICT"),
    ("24 tháng", "ATTRIBUTE_CONFLICT"), ("", "EXACT_IDENTITY_BATCH_SCOPE"),
])
def test_b001_date(dataset, expiry, reason):
    assert dataset["clean"][0]["record_id"] == "VN-B001"
    assert decide(dataset, expiry_date=expiry, package_size="400g")["reason"] == reason


def test_manual_corrections_wrong_order_and_missing_record_dates(dataset):
    row = dataset["clean"][0]
    row["manufacture_date_norm"] = row["expiry_date_norm"] = ""
    assert decide(dataset, manufacture_date="24/04/2026", expiry_date="24/04/2027")["status"] == "MATCHED"
    assert decide(dataset, manufacture_date="24/04/2028", expiry_date="24/04/2027")["reason"] == "ATTRIBUTE_CONFLICT"


def test_corrected_ocr_dates_still_require_scope(dataset):
    dates = dict(manufacture_date="24/04/2026", expiry_date="24/04/2027")
    assert decide(dataset, dict(FLAGS, scope_verified="True"), "OCR", **dates)["reason"] == "VERIFY_NOTICE_SCOPE"
    assert decide(dataset, source="OCR", **dates)["reason"] == "EXACT_IDENTITY_BATCH_SCOPE"


def test_missing_name_recovers_exact_lot_but_never_proves_it(dataset):
    d = decide(dataset, product_name="")
    assert d["reason"] == "MISSING_OR_UNVERIFIED_PRODUCT" and not d["evidence"]
    assert [r["record_id"] for r in d["candidates"]] == ["VN-B001"]


def test_candidate_union_before_truncation_and_verified_other_product(dataset):
    base = dataset["clean"][0]
    def row(i, name, lot):
        return dict(base, record_id=str(i), product_name=name, product_key=name.casefold(),
                    batch_key=lot, batch_number=lot)
    dataset["clean"] = [row(i, f"Other {i}", "0001") for i in range(12)]
    dataset["clean"].extend([row(20, "Milk Powder", "0002"), row(21, "Milk Powders", "0001")])
    dataset["review"] = dataset["supplement"] = []
    d = decide(dataset, flags={}, product_name="Milk Powder", batch_number="0001")
    ids = [r["record_id"] for r in d["candidates"]]
    assert len(ids) == len(set(ids)) == 10 and ids[0] == "20" and "21" in ids
    assert d["status"] == "UNCERTAIN"
    # v0.8: confirmed name and lot, but "Milk Powder" 0002 (one edit) and "Milk Powders" 0001 remain relevant
    # near candidates, so the absence is not verified.
    assert decide(dataset, product_name="Milk Powder", batch_number="0001")["reason"] == "NEAR_CANDIDATES_VERIFY"


@pytest.mark.parametrize("field", ["package_size", "manufacturer", "responsible_company", "geographic_scope"])
def test_all_batches_checks_documented_identity_and_scope(dataset, field):
    row = dataset["supplement"][0]
    row.update(manufacturer_key="a", manufacturer="A", package_key="400g", package_size="400g",
               responsible_company="C", geographic_scope="Hà Nội")
    values = dict(product_name=row["product_name"], batch_number="")
    assert decide(dataset, **values, expiry_date="24/04/2030")["reason"] == "ALL_BATCHES_SCOPE_VERIFIED"
    assert decide(dataset, **values, **{field: "khác"})["reason"] == "ATTRIBUTE_CONFLICT"


def test_overlapping_notices(dataset):
    base = dataset["clean"][0]
    notice = dict(deepcopy(base), record_id="scope", recall_scope="ALL_BATCHES", batch_number="", batch_key="")
    dataset["supplement"] = [notice]
    assert decide(dataset)["reason"] == "MULTIPLE_SCOPE_RECORDS"
    notice["recall_scope"] = "CONDITIONAL"
    dataset["version"] += "#2"
    assert decide(dataset)["reason"] == "CONDITIONAL_SCOPE_REVIEW"


def test_colliding_lots_rank_documented_attributes_and_keep_order(dataset):
    base = dataset["clean"][0]
    rows = [dict(base, record_id=str(i), product_name="Milk", product_key="milk",
                 package_key="200g", package_size="200g") for i in range(12)]
    rows[-1].update(package_key="400g", package_size="400g")
    dataset.update(clean=rows, review=[], supplement=[])
    def ranked():
        result = decide(dataset, product_name="Milk", package_size="400g")
        assert result["status"] == "MATCHED"
        return [c["record_id"] for c in result["candidates"]]
    ids = ranked()
    assert ids[0] == "11" and len(ids) == len(set(ids)) == 10
    dataset["clean"].reverse()
    dataset["version"] += "#2"
    assert ranked() == ids


def test_changed_version_rebuilds_lot_candidates(dataset):
    lot = dataset["clean"][0]["batch_number"]
    assert decide(dataset, product_name="", batch_number=lot)["candidates"]
    dataset["clean"][0].update(batch_key="001-new", batch_number="001-new")
    dataset["version"] += "#2"
    assert not decide(dataset, product_name="", batch_number=lot)["candidates"]
    assert decide(dataset, product_name="", batch_number="001-new")["candidates"][0]["record_id"] == "VN-B001"
