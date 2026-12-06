"""Điểm truy cập DUY NHẤT của app vào pipeline.

Ưu tiên bản thật nếu tồn tại, nếu không dùng ``stub``:
- ``recallguard.ocr``      -> load_ocr_engine, preprocess_image, run_ocr, extract (TV2)
- ``recallguard.matching`` -> match (TV3)
- ``recallguard.data``     -> load_recalls (TV2, tùy chọn; stub đã đọc đúng CSV)

Chỉ fallback khi CHÍNH module đó chưa tồn tại. Lỗi bên trong module thật (import
thiếu thư viện, sai cú pháp...) vẫn được raise để không lặng lẽ chạy bản tạm.
"""

from __future__ import annotations

import importlib
import inspect
import io
from pathlib import Path
from types import ModuleType

import numpy as np
import pandas as pd
from PIL import Image as PILImage
from PIL import ImageOps, UnidentifiedImageError

from . import stub
from .contracts import (
    CONTRACT_FUNCTIONS,
    EDITABLE_FIELDS,
    METHODS,
    RECALL_SCOPES,
    STATUSES,
    Extraction,
    Image,
    LotCandidate,
    MatchResult,
    OcrResult,
    SourceRef,
)

ROOT = stub.ROOT
ARTIFACTS = ROOT / "artifacts"
SNAPSHOT_DATE = "06/12/2026"


def _load(module_name: str, names: list[str]) -> tuple[dict, bool]:
    """Trả về (các hàm, có_phải_stub)."""
    full = f"recallguard.{module_name}"
    try:
        module: ModuleType = importlib.import_module(full)
    except ModuleNotFoundError as exc:
        if exc.name != full:
            raise
        return {n: getattr(stub, n) for n in names}, True

    funcs = {}
    for n in names:
        fn = getattr(module, n, None)
        if fn is None:
            raise ImportError(f"{full} thiếu hàm '{n}' theo contracts.py")
        expected = list(inspect.signature(CONTRACT_FUNCTIONS[n]).parameters)
        actual = list(inspect.signature(fn).parameters)
        if actual != expected:
            raise TypeError(f"{full}.{n}{tuple(actual)} sai chữ ký; contracts.py yêu cầu {tuple(expected)}")
        funcs[n] = fn
    return funcs, False


_ocr, OCR_IS_STUB = _load("ocr", ["load_ocr_engine", "preprocess_image", "run_ocr", "extract"])
_matching, MATCH_IS_STUB = _load("matching", ["match"])
_data, DATA_IS_STUB = _load("data", ["load_recalls"])

load_ocr_engine = _ocr["load_ocr_engine"]
preprocess_image = _ocr["preprocess_image"]
run_ocr = _ocr["run_ocr"]
extract = _ocr["extract"]
match = _matching["match"]
load_recalls = _data["load_recalls"]

IS_STUB = OCR_IS_STUB or MATCH_IS_STUB
"""True nếu OCR hoặc matching đang dùng bản tạm (load_recalls của stub là đọc CSV thật)."""
STUB_PARTS = [name for name, s in (("OCR/trích xuất", OCR_IS_STUB), ("Matching", MATCH_IS_STUB)) if s]


# --------------------------------------------------------------------------- Tiện ích cho app


def decode_image(data: bytes) -> Image:
    """Bytes JPEG/PNG -> ảnh RGB uint8. Raise ValueError nếu không đọc được."""
    try:
        img = PILImage.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Không đọc được tệp ảnh (chỉ hỗ trợ JPEG/PNG).") from exc
    return np.asarray(img)


def apply_user_edits(base: Extraction, edits: dict[str, str]) -> Extraction:
    """Tạo Extraction cuối từ kết quả OCR + giá trị người dùng nhập ở form.

    ``edits`` có khóa trong EDITABLE_FIELDS; chuỗi rỗng = không có giá trị.
    Trường giữ nguyên giá trị OCR -> "OCR"; khác hoặc OCR không có -> "USER_INPUT".
    Kết quả OCR ban đầu (``base``) không bị sửa, để so sánh E4.
    """
    ocr_values = {
        "product_name": base.product_name,
        "lot": base.lot_candidates[0].value if base.lot_candidates else None,
        "mfg_date": base.mfg_date,
        "exp_date": base.exp_date,
        "pack_size": base.pack_size,
    }
    final: dict[str, str | None] = {}
    sources: dict[str, str] = {}
    for key in EDITABLE_FIELDS:
        value = (edits.get(key) or "").strip() or None
        final[key] = value
        if value is not None:
            sources[key] = "OCR" if value == ocr_values[key] else "USER_INPUT"

    lot = final["lot"]
    if lot is None:
        lots: list[LotCandidate] = []
    elif sources.get("lot") == "OCR":
        lots = list(base.lot_candidates)
    else:
        lots = [LotCandidate(value=lot)]

    return Extraction(
        product_name=final["product_name"],
        lot_candidates=lots,
        mfg_date=final["mfg_date"],
        exp_date=final["exp_date"],
        pack_size=final["pack_size"],
        raw_text=base.raw_text,
        field_sources=sources,
    )


def merge_ocr(results: list[list[OcrResult]]) -> list[OcrResult]:
    """Gộp kết quả OCR của nhiều ảnh cùng một sản phẩm."""
    return [r for per_image in results for r in per_image]


def filter_recalls(
    df: pd.DataFrame,
    query: str = "",
    scopes: list[str] | None = None,
    flags: list[str] | None = None,
    categories: list[str] | None = None,
) -> pd.DataFrame:
    """Lọc kho thu hồi cho tab tra cứu. Tìm không phân biệt hoa/thường trên
    tên SP, số lô, doanh nghiệp, số văn bản, mã hồ sơ."""
    mask = pd.Series(True, index=df.index)
    if query.strip():
        q = query.strip().lower()
        cols = ["product_name", "batch_number", "responsible_company", "document_number", "recall_id", "brand"]
        hay = df[cols].apply(lambda s: s.str.lower()).agg(" | ".join, axis=1)
        mask &= hay.str.contains(q, regex=False)
    for col, values in (("recall_scope", scopes), ("quality_flag", flags), ("product_category", categories)):
        if values:
            mask &= df[col].isin(values)
    return df[mask]


def recall_summary(df: pd.DataFrame) -> dict[str, int]:
    return {
        "records": int(df["recall_id"].nunique()),
        "rows": len(df),
        "eligible": int((df["matching_eligible"] == "true").sum()),
    }


def list_evaluation_artifacts() -> dict[str, list[Path]]:
    """Các file TV3 xuất ra artifacts/metrics và artifacts/figures (bỏ .gitkeep)."""
    out = {}
    for sub, exts in (("metrics", {".csv", ".json", ".md", ".txt"}), ("figures", {".png", ".jpg", ".jpeg", ".svg"})):
        folder = ARTIFACTS / sub
        out[sub] = sorted(p for p in folder.glob("*") if p.is_file() and p.suffix.lower() in exts)
    return out


__all__ = [
    "IS_STUB", "STUB_PARTS", "OCR_IS_STUB", "MATCH_IS_STUB", "DATA_IS_STUB", "SNAPSHOT_DATE",
    "load_ocr_engine", "preprocess_image", "run_ocr", "extract", "match", "load_recalls",
    "decode_image", "apply_user_edits", "merge_ocr", "filter_recalls", "recall_summary",
    "list_evaluation_artifacts",
    "Extraction", "LotCandidate", "MatchResult", "OcrResult", "SourceRef",
    "METHODS", "STATUSES", "RECALL_SCOPES", "EDITABLE_FIELDS",
]
