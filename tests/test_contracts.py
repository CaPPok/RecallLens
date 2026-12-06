import csv
import inspect

import numpy as np
import pandas as pd
import pytest

from recallguard import api, contracts, stub
from recallguard.contracts import Extraction, LotCandidate, MatchResult, OcrResult, SourceRef

RAW = stub.DATA_RAW


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return stub.load_recalls()


def ext(name=None, lot=None) -> Extraction:
    return Extraction(product_name=name, lot_candidates=[LotCandidate(lot)] if lot else [])


# --------------------------------------------------------------------------- Chữ ký


@pytest.mark.parametrize("name", list(contracts.CONTRACT_FUNCTIONS))
def test_stub_signatures_match_contract(name):
    expected = inspect.signature(contracts.CONTRACT_FUNCTIONS[name]).parameters
    assert list(inspect.signature(getattr(stub, name)).parameters) == list(expected)


def test_api_falls_back_to_stub_when_no_real_modules():
    assert api.IS_STUB is True
    assert api.match is stub.match and api.run_ocr is stub.run_ocr


def test_api_uses_real_module_and_checks_signature(monkeypatch):
    import sys
    import types

    real = types.ModuleType("recallguard.matching")
    real.match = lambda method, extraction, recalls_df: None
    monkeypatch.setitem(sys.modules, "recallguard.matching", real)
    funcs, is_stub = api._load("matching", ["match"])
    assert not is_stub and funcs["match"] is real.match

    real.match = lambda method, extraction: None
    with pytest.raises(TypeError):
        api._load("matching", ["match"])


# --------------------------------------------------------------------------- OCR / extract


def test_stub_ocr_and_extract_types():
    img = np.zeros((32, 48, 3), dtype=np.uint8)
    out = stub.run_ocr(img)
    assert isinstance(out, list) and all(isinstance(r, OcrResult) for r in out)
    assert stub.run_ocr(img, stub.load_ocr_engine()) == []

    pre = stub.preprocess_image(img)
    assert isinstance(pre, np.ndarray) and pre.shape == img.shape and pre.dtype == np.uint8

    e = stub.extract(out)
    assert isinstance(e, Extraction)
    assert e.product_name is None and e.lot_candidates == [] and e.raw_text == ""


def test_decode_image_rejects_garbage():
    with pytest.raises(ValueError):
        api.decode_image(b"not an image")


# --------------------------------------------------------------------------- load_recalls


def test_load_recalls_shape_and_string_dtype(df):
    assert len(df) == 238 + 48
    assert df[contracts.SOURCE_TABLE_COL].value_counts().to_dict() == {"recalls": 238, "bo_sung": 48}
    assert len(df.columns) == 39 + 1
    assert all(pd.api.types.is_string_dtype(df[c]) for c in df.columns)
    assert not df.isna().any().any()  # ô trống là "", không phải NaN


@pytest.mark.parametrize("table", list(stub.RECALL_FILES))
def test_load_recalls_keeps_raw_strings(df, table):
    with open(RAW / stub.RECALL_FILES[table], encoding="utf-8-sig", newline="") as f:
        raw = list(csv.DictReader(f))
    part = df[df[contracts.SOURCE_TABLE_COL] == table]
    for col in ("batch_number", "barcode", "declaration_number", "document_number", "manufacture_date", "expiry_date"):
        assert part[col].tolist() == [r[col] for r in raw], col


def test_leading_zero_lots_preserved(df):
    lots = set(df["batch_number"])
    assert {"0625", "0924", "01.02.25", "01-2023"} <= lots


# --------------------------------------------------------------------------- match


def check_result(res: MatchResult, method: str):
    assert isinstance(res, MatchResult)
    assert res.status in contracts.STATUSES and res.method == method
    assert all(isinstance(r, dict) for r in res.matched_records + res.scope_matches)
    assert all(isinstance(x, str) for x in res.reasons) and res.reasons
    assert all(isinstance(s, SourceRef) and s.source_url for s in res.sources)


@pytest.mark.parametrize("method", contracts.METHODS)
def test_match_types_for_all_methods(df, method):
    for e in (ext(), ext("Nestlé NAN OPTIPRO PLUS 2 800g", "51700017C2"), ext("Không có", "X")):
        check_result(stub.match(method, e, df), method)


def test_exact_name_and_lot_is_matched(df):
    res = stub.match("M1", ext(" nestlé nan optipro plus 2 800G ", "51700017 c2"), df)
    assert res.status == "MATCHED"
    assert [r["batch_number"] for r in res.matched_records] == ["51700017C2"]
    assert res.sources and res.sources[0].source_url.startswith("https://")


def test_same_name_other_lot_is_not_matched(df):
    assert stub.match("M1", ext("Nestlé NAN OPTIPRO PLUS 2 800g", "99999999Z9"), df).status == "NOT_MATCHED"


def test_lot_of_other_product_is_uncertain(df):
    res = stub.match("M1", ext("Nestlé NAN OPTIPRO PLUS 2 800g", "51700017C1"), df)
    assert res.status == "UNCERTAIN"
    assert res.matched_records[0]["product_name"] == "Nestlé NAN OPTIPRO PLUS 1 800g"


def test_missing_lot_is_uncertain_but_m0_ignores_lot(df):
    e = ext("Nestlé NAN OPTIPRO PLUS 2 800g")
    assert stub.match("M1", e, df).status == "UNCERTAIN"
    assert stub.match("M0", e, df).status == "MATCHED"


def test_review_row_is_uncertain(df):
    assert stub.match("M1", ext("BAVEGATO", "0625"), df).status == "UNCERTAIN"


def test_all_batches_scope_reported_regardless_of_lot(df):
    row = df[df["recall_scope"] == "ALL_BATCHES"].iloc[0]
    res = stub.match("M1", ext(row["product_name"], "LOT-BAT-KY"), df)
    assert res.status == "UNCERTAIN"
    assert [r["record_id"] for r in res.scope_matches] == [row["record_id"]]
    assert res.matched_records == []


def test_match_does_not_modify_dataframe(df):
    before = df.copy()
    stub.match("M2", ext("Nestlé NAN OPTIPRO PLUS 2 800g", "51700017C2"), df)
    pd.testing.assert_frame_equal(df, before)


# --------------------------------------------------------------------------- tiện ích api


def test_apply_user_edits_marks_sources():
    base = Extraction(product_name="NAN", lot_candidates=[LotCandidate("ABC", 0.9)], raw_text="NAN ABC")
    out = api.apply_user_edits(base, {"product_name": "NAN", "lot": "ABD", "exp_date": "", "pack_size": "800g"})
    assert out.field_sources == {"product_name": "OCR", "lot": "USER_INPUT", "pack_size": "USER_INPUT"}
    assert [c.value for c in out.lot_candidates] == ["ABD"] and out.exp_date is None
    assert base.lot_candidates[0].value == "ABC"  # kết quả OCR gốc giữ nguyên cho E4


def test_filter_recalls(df):
    out = api.filter_recalls(df, "51700017c2")
    assert out["batch_number"].tolist() == ["51700017C2"]
    assert set(api.filter_recalls(df, scopes=["ALL_BATCHES"])["recall_scope"]) == {"ALL_BATCHES"}
