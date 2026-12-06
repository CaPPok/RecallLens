"""Hợp đồng giao tiếp giữa OCR (TV2), Matching (TV3) và Web Demo (TV4).

File này CHỈ định nghĩa kiểu dữ liệu và chữ ký hàm, không chứa logic.
Bản cài đặt thật đặt ở:

- ``src/recallguard/ocr.py``      (TV2): ``load_ocr_engine``, ``preprocess_image``,
  ``run_ocr``, ``extract``
- ``src/recallguard/matching.py`` (TV3): ``match``
- ``src/recallguard/data.py``     (TV2, tùy chọn): ``load_recalls``

``api.py`` tự dùng bản thật khi file tồn tại, nếu không thì dùng ``stub.py``,
và kiểm tra tên tham số khớp với chữ ký ở đây. GIỮ NGUYÊN CHỮ KÝ HÀM; muốn
đổi thì báo cả nhóm và sửa file này trước.

Quy ước chung (theo DRAFT v0.4):
- Mã lô, mã vạch, số văn bản luôn là ``str``; không ép kiểu số.
- Trường không có giá trị là ``None`` (dataclass) hoặc ``""`` (DataFrame),
  không tự điền ngày hoặc mã lô.
- Ngày tháng là chuỗi ISO ``YYYY-MM-DD`` nếu đã chuẩn hóa được; nếu không,
  giữ chuỗi gốc để bước kiểm tra báo INVALID.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Kiểu dùng chung
# ---------------------------------------------------------------------------

Image = np.ndarray
"""Ảnh RGB ``uint8`` dạng ``(H, W, 3)``. App giải mã bytes upload thành kiểu này."""

Point = tuple[float, float]
BBox = list[Point]
"""Đa giác 4 điểm (x, y) theo pixel, thứ tự như EasyOCR/PaddleOCR trả về."""

Status = Literal["MATCHED", "NOT_MATCHED", "UNCERTAIN"]
Method = Literal["M0", "M1", "M2"]
FieldSource = Literal["OCR", "USER_INPUT", "USER_CONFIRMED"]

STATUSES: tuple[str, ...] = ("MATCHED", "NOT_MATCHED", "UNCERTAIN")
METHODS: tuple[str, ...] = ("M0", "M1", "M2")
RECALL_SCOPES: tuple[str, ...] = ("SPECIFIC_BATCH", "ALL_BATCHES", "CONDITIONAL")

# Tên trường trong Extraction mà người dùng được sửa ở form (F04).
EDITABLE_FIELDS: tuple[str, ...] = ("product_name", "lot", "mfg_date", "exp_date", "pack_size")

# Cột do load_recalls thêm vào (không có trong CSV gốc): "recalls" | "bo_sung".
SOURCE_TABLE_COL = "source_table"


# ---------------------------------------------------------------------------
# Dataclass
# ---------------------------------------------------------------------------


@dataclass
class OcrResult:
    """Một dòng/vùng chữ OCR đọc được."""

    text: str
    confidence: float | None = None
    """0..1 nếu engine có trả về, ngược lại None."""
    bbox: BBox | None = None


@dataclass
class LotCandidate:
    """Một ứng viên số lô. Giữ nguyên chuỗi đọc được (không thay O/0, I/1)."""

    value: str
    confidence: float | None = None


@dataclass
class Extraction:
    """Thông tin trích xuất từ OCR, có thể đã được người dùng sửa/bổ sung."""

    product_name: str | None = None
    lot_candidates: list[LotCandidate] = field(default_factory=list)
    """Sắp xếp giảm dần theo độ tin cậy. Rỗng nếu không thấy số lô."""
    mfg_date: str | None = None
    exp_date: str | None = None
    pack_size: str | None = None
    raw_text: str = ""
    """Toàn bộ text OCR gốc, giữ để đánh giá E1/E4 và hiển thị."""
    field_sources: dict[str, FieldSource] = field(default_factory=dict)
    """Nguồn của từng trường trong EDITABLE_FIELDS: "OCR" | "USER_INPUT" | "USER_CONFIRMED".
    Bắt buộc phân biệt để không tính giá trị nhập tay vào thành tích OCR."""


@dataclass
class SourceRef:
    """Nguồn của một hồ sơ thu hồi, lấy từ cột ``source_url`` và ``source_locator``."""

    source_url: str
    source_locator: str = ""


@dataclass
class MatchResult:
    """Kết quả đối sánh một Extraction với kho thu hồi."""

    status: Status
    method: Method
    matched_records: list[dict[str, str]] = field(default_factory=list)
    """Các dòng CSV (dict cột -> chuỗi) khớp theo LÔ (recall_scope=SPECIFIC_BATCH),
    hoặc các ứng viên cần xác minh khi status=UNCERTAIN."""
    reasons: list[str] = field(default_factory=list)
    """Lý do bằng tiếng Việt, hiển thị trực tiếp cho người dùng."""
    sources: list[SourceRef] = field(default_factory=list)
    """Nguồn của mọi dòng trong matched_records và scope_matches (không trùng lặp)."""
    scope_matches: list[dict[str, str]] = field(default_factory=list)
    """Dòng thu hồi theo PHẠM VI (recall_scope=ALL_BATCHES hoặc CONDITIONAL) trùng
    định danh sản phẩm, bất kể số lô. App hiển thị cảnh báo riêng cho các dòng này."""


# ---------------------------------------------------------------------------
# Chữ ký hàm — bản thật cài ở ocr.py / matching.py / data.py
# ---------------------------------------------------------------------------


def load_ocr_engine() -> Any:
    """[TV2] Khởi tạo engine OCR (nạp model). Gọi một lần; app cache bằng
    ``st.cache_resource``. Trả về None nếu engine không cần khởi tạo."""
    raise NotImplementedError


def preprocess_image(image: Image) -> Image:
    """[TV2] Tiền xử lý ảnh trước OCR (E1 so sánh có/không tiền xử lý).
    Trả về ảnh cùng định dạng ``Image``; không sửa ảnh đầu vào tại chỗ."""
    raise NotImplementedError


def run_ocr(image: Image, engine: Any = None) -> list[OcrResult]:
    """[TV2] Chạy OCR trên một ảnh.

    ``engine`` là đối tượng từ ``load_ocr_engine()``; nếu None thì tự khởi tạo.
    Gọi ``run_ocr(image)`` vẫn hợp lệ. Trả về list rỗng nếu không đọc được chữ.
    Không raise khi ảnh không có chữ; chỉ raise ValueError khi ảnh hỏng.
    """
    raise NotImplementedError


def extract(ocr: list[OcrResult]) -> Extraction:
    """[TV2] Trích xuất tên SP, ứng viên số lô, NSX, HSD, quy cách từ kết quả OCR
    (có thể gộp từ nhiều ảnh của cùng sản phẩm).

    Trường không thấy hoặc chỉ là chỉ dẫn (vd. "Xem PRODUCTION CODE") để None;
    không bịa giá trị. ``field_sources`` đánh "OCR" cho trường có giá trị.
    """
    raise NotImplementedError


def match(method: Method, extraction: Extraction, recalls_df: pd.DataFrame) -> MatchResult:
    """[TV3] Đối sánh ``extraction`` với kho ``recalls_df`` (từ ``load_recalls()``).

    - M0: chỉ theo tên/định danh (baseline, không dùng khẳng định lô).
    - M1: tên + số lô chính xác.
    - M2: chuẩn hóa, tìm ứng viên gần đúng, đối sánh đa thuộc tính và xác minh.
      Fuzzy chỉ tạo ứng viên; mã gần giống -> UNCERTAIN, không tự xác nhận.

    Bắt buộc:
    - Thiếu tên/lô, mâu thuẫn, khớp dòng ``matching_eligible != "true"`` -> UNCERTAIN
      kèm lý do nêu trường cần xác minh.
    - Điền ``scope_matches`` với các dòng ALL_BATCHES/CONDITIONAL trùng định danh.
    - ``sources`` lấy từ ``source_url``/``source_locator`` của các dòng trả về.
    - Không sửa ``recalls_df``.
    """
    raise NotImplementedError


def load_recalls() -> pd.DataFrame:
    """[TV2] Đọc kho thu hồi: gộp ``RecallGuard_VN_recalls_v04.csv`` (theo lô) và
    ``RecallGuard_VN_bo_sung_v04.csv`` (bổ sung) trong ``data/raw/``.

    - Mọi cột là chuỗi (dtype=str); ô trống là ``""``, không phải NaN/0.
    - Giữ nguyên 39 cột gốc và thêm cột ``source_table`` = "recalls" | "bo_sung".
    - Không tự điền ngày, mã lô hay bất kỳ trường thiếu nào.
    """
    raise NotImplementedError


CONTRACT_FUNCTIONS = {
    "load_ocr_engine": load_ocr_engine,
    "preprocess_image": preprocess_image,
    "run_ocr": run_ocr,
    "extract": extract,
    "match": match,
    "load_recalls": load_recalls,
}
