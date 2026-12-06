"""Bản cài đặt TẠM theo đúng ``contracts.py`` để app chạy được khi chưa có code thật.

- OCR/extract: trả về rỗng; người dùng nhập tay ở form.
- match: khớp chuỗi chính xác (NFC, viết hoa, bỏ mọi khoảng trắng) theo tên
  và số lô người dùng nhập. KHÔNG phải M0/M1/M2 chính thức, không dùng để báo cáo
  kết quả thực nghiệm.
- load_recalls: đọc 2 CSV trong data/raw/, mọi cột dạng chuỗi.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image as PILImage
from PIL import ImageOps

from .contracts import (
    METHODS,
    SOURCE_TABLE_COL,
    Extraction,
    Image,
    MatchResult,
    Method,
    OcrResult,
    SourceRef,
)

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
RECALL_FILES = {
    "recalls": "RecallGuard_VN_recalls_v04.csv",
    "bo_sung": "RecallGuard_VN_bo_sung_v04.csv",
}

STUB_NOTE = "Bản tạm: khớp chuỗi chính xác (viết hoa, bỏ khoảng trắng); chưa kiểm tra NSX/HSD/quy cách."


# --------------------------------------------------------------------------- OCR (TV2)


def load_ocr_engine() -> Any:
    return None


def preprocess_image(image: Image) -> Image:
    """Tạm: chuyển xám + tự cân bằng tương phản. TV2 thay bằng quy trình thật."""
    gray = ImageOps.autocontrast(PILImage.fromarray(image).convert("L"))
    return np.asarray(gray.convert("RGB"))


def run_ocr(image: Image, engine: Any = None) -> list[OcrResult]:
    return []


def extract(ocr: list[OcrResult]) -> Extraction:
    return Extraction(raw_text="\n".join(r.text for r in ocr))


# --------------------------------------------------------------------------- Data


def load_recalls() -> pd.DataFrame:
    frames = []
    for table, filename in RECALL_FILES.items():
        df = pd.read_csv(
            DATA_RAW / filename,
            dtype=str,
            encoding="utf-8-sig",
            keep_default_na=False,  # ô trống -> "", không thành NaN
            na_filter=False,  # không biến "NA"/"NULL" thành NaN (có thể là mã lô)
        )
        df[SOURCE_TABLE_COL] = table
        frames.append(df)
    if list(frames[0].columns) != list(frames[1].columns):
        raise ValueError("Hai file CSV thu hồi không cùng schema.")
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------- Matching (TV3)


def _norm(value: str | None) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", value or "")).upper()


def _records(df: pd.DataFrame) -> list[dict[str, str]]:
    return df.to_dict("records")


def _sources(*record_lists: list[dict[str, str]]) -> list[SourceRef]:
    seen: set[tuple[str, str]] = set()
    out: list[SourceRef] = []
    for records in record_lists:
        for r in records:
            key = (r.get("source_url", ""), r.get("source_locator", ""))
            if key[0] and key not in seen:
                seen.add(key)
                out.append(SourceRef(*key))
    return out


def match(method: Method, extraction: Extraction, recalls_df: pd.DataFrame) -> MatchResult:
    if method not in METHODS:
        raise ValueError(f"method phải là một trong {METHODS}, nhận {method!r}")

    name = _norm(extraction.product_name)
    lots = {_norm(c.value) for c in extraction.lot_candidates} - {""}
    reasons = [STUB_NOTE]
    if method == "M2":
        reasons.append("Bản tạm: M2 chưa được cài đặt, đang dùng quy tắc của M1.")

    df = recalls_df
    is_batch = df["recall_scope"] == "SPECIFIC_BATCH"
    is_scope = df["recall_scope"].isin(["ALL_BATCHES", "CONDITIONAL"])
    name_hit = df["product_name"].map(_norm) == name if name else pd.Series(False, index=df.index)
    lot_hit = df["batch_number"].map(_norm).isin(lots)

    scope = _records(df[is_scope & name_hit])
    records: list[dict[str, str]] = []

    if not name:
        status = "UNCERTAIN"
        reasons.append("Thiếu tên sản phẩm: cần nhập hoặc chụp mặt có tên sản phẩm.")
        records = _records(df[is_batch & lot_hit])
        if records:
            reasons.append("Số lô có trong kho; xác minh tên sản phẩm trên bao bì với các hồ sơ dưới đây.")
    elif method == "M0":
        records = _records(df[is_batch & name_hit])
        if records:
            status = "MATCHED"
            reasons.append("M0 chỉ khớp theo tên, bỏ qua số lô (baseline; không khẳng định lô).")
        else:
            status = "NOT_MATCHED"
            reasons.append("Không có hồ sơ thu hồi theo lô trùng tên sản phẩm.")
    elif not lots:
        status = "UNCERTAIN"
        reasons.append("Thiếu số lô: cần chụp vùng LOT/BATCH hoặc nhập tay.")
        records = _records(df[is_batch & name_hit])
    else:
        exact = df[is_batch & name_hit & lot_hit]
        other = df[is_batch & lot_hit & ~name_hit]
        if not exact.empty:
            records = _records(exact)
            review = exact[exact["matching_eligible"] != "true"]
            if review.empty:
                status = "MATCHED"
                reasons.append("Tên sản phẩm và số lô trùng hồ sơ thu hồi.")
            else:
                status = "UNCERTAIN"
                flags = ", ".join(sorted(set(review["quality_flag"]) - {""})) or "không rõ"
                reasons.append(f"Trùng hồ sơ đang cần rà soát (quality_flag: {flags}); cần xác minh thêm.")
        elif not other.empty:
            status = "UNCERTAIN"
            records = _records(other)
            reasons.append("Số lô có trong hồ sơ của sản phẩm khác tên; kiểm tra lại tên, phiên bản, quy cách.")
        elif name_hit.any():
            status = "NOT_MATCHED"
            reasons.append("Tên sản phẩm có trong kho nhưng số lô không trùng lô nào được công bố.")
        else:
            status = "NOT_MATCHED"
            reasons.append("Không có hồ sơ thu hồi trùng tên và số lô.")

    if scope:
        reasons.append("Tên trùng sản phẩm bị thu hồi theo phạm vi (toàn bộ/có điều kiện), xem cảnh báo riêng.")
        if status == "NOT_MATCHED":
            status = "UNCERTAIN"
            reasons.append("Cần xác minh định danh (số tự công bố, đơn vị chịu trách nhiệm) với văn bản nguồn.")

    return MatchResult(
        status=status,
        method=method,
        matched_records=records,
        reasons=reasons,
        sources=_sources(records, scope),
        scope_matches=scope,
    )
