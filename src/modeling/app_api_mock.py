"""Mock engine: same signatures as src/modeling/app_api.py (contract v0.3).

Used only when RECALLLENS_ENGINE=mock; the UI must then show "DỮ LIỆU MÔ PHỎNG".
All data here is fake ("SẢN PHẨM MẪU …", "VB-MẪU-…"); every result has "mock": True.

Deterministic behaviour (contract section 7):
- `extract_images`: runs the real rule-based `extract` on fixed fake OCR lines
  (product "SẢN PHẨM MẪU A", lot "0725"); no OCR model is loaded.
- `decide`: same steps as the real wrapper (to_query, flags only from
  `confirmations`, shared AppMatcher M2, review guard), but always matched
  against MOCK_DATASET, so results depend only on the fields and the user input.
  Lot "ERR" raises EngineError("OCR_FAILED"). The `dataset` argument is
  validated exactly like the real engine, then ignored.
"""
from __future__ import annotations

import copy

from PIL import Image

from src.modeling.app_contract import (DATASET_COLUMNS, INPUT_SOURCES,
                                       MAX_IMAGES, EngineError, apply_review_guard,
                                       validate_dataset)
from src.modeling.extraction import extract
from src.modeling.matching_app import AppMatcher, app_query
from src.modeling.app_api import add_batch_references, parse_date  # noqa: F401 (same rules as the real engine)
from src.utils.data_utils import name_key, text

__all__ = ["EngineError", "extract_images", "decide", "parse_date", "MOCK_DATASET"]

VARIANTS = ("original", "gray_resize", "clahe", "adaptive_threshold")
SNAPSHOT = "mock"
DISCLAIMER = ("Kết quả mô phỏng từ dữ liệu mẫu, không phải đối chiếu với hồ sơ thu hồi thật; "
              "không xác nhận tình trạng an toàn của sản phẩm.")


def _row(record_id, recall_id, product, lot, scope, doc, **extra):
    """Build one fake record with all 62 contract keys (str, "" when unknown)."""
    row = dict.fromkeys(DATASET_COLUMNS, "")
    row.update(
        record_id=record_id, recall_id=recall_id, product_name=product,
        product_category="Thực phẩm mẫu", brand="NHÃN MẪU", package_size="500 g",
        batch_number=lot, manufacturer="CÔNG TY MẪU", responsible_company="CÔNG TY MẪU",
        recall_scope=scope, market="VN", geographic_scope="Toàn quốc (mẫu)",
        notice_date="01/02/2026", notice_month="02/2026", document_number=doc,
        issuing_authority="CƠ QUAN MẪU", recall_type="Thu hồi tự nguyện (mẫu)",
        recall_reason="Lý do mẫu", status_as_of_snapshot="UNKNOWN_CURRENT_STATUS",
        source_url="https://example.invalid/" + doc.lower(), source_locator="Mục 1 (mẫu)",
        source_file="mock", source_table="mock",
        product_key=name_key(product), batch_key=lot, manufacturer_key=name_key("CÔNG TY MẪU"),
        package_key=name_key("500 g"), notice_date_norm="2026-02-01", notice_date_state="AVAILABLE",
        notice_month_norm="2026-02", batch_length=str(len(lot)) if lot else "",
        leading_zero="True" if lot.startswith("0") else "False",
    )
    if lot:
        row.update(manufacture_date="01/01/2026", expiry_date="01/01/2027",
                   manufacture_date_norm="2026-01-01", manufacture_date_state="AVAILABLE",
                   expiry_date_norm="2027-01-01", expiry_date_state="AVAILABLE")
    row.update(extra)
    return row


MOCK_DATASET = {
    "clean": [
        _row("VN-B-MAU-001", "RC-MAU-001", "SẢN PHẨM MẪU A", "0725", "SPECIFIC_BATCH", "VB-MẪU-001"),
        _row("VN-B-MAU-002", "RC-MAU-002", "BÁNH QUY MẪU B", "0001", "SPECIFIC_BATCH", "VB-MẪU-002"),
    ],
    "review": [
        _row("VN-B-MAU-901", "RC-MAU-901", "SỮA BỘT MẪU C", "0042", "SPECIFIC_BATCH", "VB-MẪU-901",
             verification_note="Nguồn cần xác minh (mẫu)",
             preprocessing_review_reason="SOURCE_REVIEW_MOCK"),
    ],
    "supplement": [
        _row("VN-S-MAU-001", "RC-MAU-101", "NƯỚC TƯƠNG MẪU D", "", "ALL_BATCHES", "VB-MẪU-101"),
        _row("VN-S-MAU-002", "RC-MAU-102", "KẸO DẺO MẪU E", "", "CONDITIONAL", "VB-MẪU-102",
             verification_note="Chỉ áp dụng cho lô nhập khẩu bởi CÔNG TY MẪU (mẫu)"),
    ],
    "version": "fixture-1",
}

_BOX = lambda y: [[40.0, y], [760.0, y], [760.0, y + 40.0], [40.0, y + 40.0]]  # noqa: E731
MOCK_OCR_LINES = [
    {"text": "Tên sản phẩm: SẢN PHẨM MẪU A", "confidence": 0.98, "polygon": _BOX(20.0)},
    {"text": "Khối lượng tịnh: 500 g", "confidence": 0.95, "polygon": _BOX(80.0)},
    {"text": "Số lô: 0725", "confidence": 0.97, "polygon": _BOX(140.0)},
    {"text": "NSX: 01/01/2026", "confidence": 0.96, "polygon": _BOX(200.0)},
    {"text": "HSD: 01/01/2027", "confidence": 0.96, "polygon": _BOX(260.0)},
    {"text": "Nhà sản xuất: CÔNG TY MẪU", "confidence": 0.94, "polygon": _BOX(320.0)},
]


def extract_images(images: list[Image.Image], variant: str = "original") -> dict:
    """Mock of app_api.extract_images.

    Input: 1–4 PIL images (content ignored), variant name.
    Output: {"ocr_lines", "fields", "mock": True}; raises EngineError("INVALID_IMAGE").
    """
    if not isinstance(images, (list, tuple)) or not 1 <= len(images) <= MAX_IMAGES:
        raise EngineError("INVALID_IMAGE", f"cần 1–{MAX_IMAGES} ảnh")
    if not all(isinstance(im, Image.Image) for im in images):
        raise EngineError("INVALID_IMAGE", "mỗi ảnh phải là PIL.Image.Image")
    if variant not in VARIANTS:
        raise ValueError(f"variant không hợp lệ: {variant!r}")
    lines = [dict(copy.deepcopy(line), image_index=0) for line in MOCK_OCR_LINES]
    return {"ocr_lines": lines, "fields": extract(lines), "mock": True}


_MATCHER = AppMatcher(MOCK_DATASET["clean"], MOCK_DATASET["review"], MOCK_DATASET["supplement"])
_REVIEW_IDS = {r["record_id"] for r in MOCK_DATASET["review"]}


def decide(fields: dict, corrections: dict | None, confirmations: dict | None, dataset: dict,
           *, input_source: str = "OCR") -> dict:
    """Mock of app_api.decide (contract section 4).

    Input: fields from extract_images (or built for manual lookup), user corrections,
    user confirmations, dataset from load_recall_dataset(), input_source "OCR"|"MANUAL".
    Output: decision dict with "mock": True. Raises EngineError for technical
    failures and ValueError for an unknown input_source.
    """
    if input_source not in INPUT_SOURCES:
        raise ValueError(f"input_source phải thuộc {INPUT_SOURCES}: {input_source!r}")
    validate_dataset(dataset)
    query = app_query(fields, corrections, confirmations, input_source, dataset_version=MOCK_DATASET["version"])
    if text(query["batch_number"]).upper() == "ERR":
        raise EngineError("OCR_FAILED", "lỗi OCR mô phỏng (mã lô ERR)")
    decision = apply_review_guard(_MATCHER.match(query, "M2"), _REVIEW_IDS)
    decision = add_batch_references(decision, query, _MATCHER)
    return dict(decision, snapshot=SNAPSHOT, dataset_version=MOCK_DATASET["version"],
                input_source=input_source, disclaimer=DISCLAIMER, mock=True)
