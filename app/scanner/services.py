"""Lớp nối DUY NHẤT giữa web (scanner) và engine/dữ liệu trong ``src/``.

Không module nào khác của web import ``src``. Chữ ký engine đang bọc (xem src/):

- ``src.modeling.ocr.RapidEngine(device='cpu')`` -> ``.recognize(arr)``
- ``src.modeling.pipeline.analyze_images(engine, matcher, images, variant='original',
  corrections=None, scope_verified=False)`` -> ``{'ocr_lines', 'fields', 'query', 'decision'}``
- ``src.modeling.extraction.extract(lines)`` -> fields;
  ``to_query(fields, corrections=None, scope_verified=False)`` -> query
- ``src.modeling.matching.RecallMatcher(clean, review, supplement)``;
  ``.match(query, method='M2')`` -> ``{'method', 'status', 'reason', 'snapshot',
  'evidence', 'candidates', 'disclaimer'}``

Lỗi kỹ thuật luôn raise ``ScannerServiceError`` (và lớp con), KHÔNG BAO GIỜ được
biến thành NOT_MATCHED.
"""

from __future__ import annotations

import hashlib
import logging
import sys
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:  # để import được package ``src`` khi chạy từ app/
    sys.path.insert(0, str(ROOT))

METHOD = "M2"  # Web luôn dùng M2; M0/M1 chỉ để so sánh nghiên cứu (docs/MODELING_EVALUATION.md).
FIELDS = ("product_name", "batch_number", "manufacture_date", "expiry_date", "package_size", "manufacturer")
DATA_FILES = {
    "clean": "recall_batch_clean.csv",
    "review": "recall_batch_review.csv",
    "supplement": "recall_supplement.csv",
}
# Cột hồ sơ bổ sung vào evidence (matcher chỉ trả một phần cột).
EXTRA_EVIDENCE_COLS = ("issuing_authority", "notice_date", "notice_date_norm", "notice_month", "recall_type",
                       "secondary_source_url", "verification_note", "quality_flag")


# --------------------------------------------------------------------------- Lỗi


class ScannerServiceError(Exception):
    """Lỗi kỹ thuật: chưa đối chiếu được. UI hiển thị trạng thái ERROR."""

    http_status = 500
    user_message = "Đã xảy ra lỗi kỹ thuật khi xử lý. Vui lòng thử lại."

    def __init__(self, detail: str = "", user_message: str | None = None):
        super().__init__(detail or self.user_message)
        if user_message:
            self.user_message = user_message


class EngineUnavailableError(ScannerServiceError):
    http_status = 503
    user_message = "Bộ nhận dạng chữ (OCR) chưa sẵn sàng trên máy chủ. Bạn có thể dùng Tra cứu thủ công."


class DataUnavailableError(ScannerServiceError):
    http_status = 503
    user_message = "Không đọc được dữ liệu thu hồi trên máy chủ, chưa thể đối chiếu."


class ProcessingError(ScannerServiceError):
    http_status = 500
    user_message = "Không xử lý được ảnh. Hãy chụp lại rõ hơn hoặc dùng Tra cứu thủ công."


# --------------------------------------------------------------------------- Dữ liệu thu hồi


@dataclass(frozen=True)
class RecallDataset:
    clean: list[dict[str, str]]
    review: list[dict[str, str]]
    supplement: list[dict[str, str]]
    snapshot: str  # ISO, ví dụ "2026-12-06"
    version: str  # sha1 rút gọn của 3 file CSV
    source_dir: Path

    def by_id(self) -> dict[str, dict[str, str]]:
        return {r["record_id"]: r for r in (*self.clean, *self.review, *self.supplement)}


def data_dir() -> Path:
    return Path(getattr(settings, "RECALLLENS_DATA_DIR", ROOT / "data" / "processed"))


def engine_snapshot() -> str:
    """Ngày snapshot do engine khai báo; không raise (dùng cho footer)."""
    try:
        from src.modeling.matching import SNAPSHOT
    except Exception:  # noqa: BLE001 - footer không được làm hỏng trang
        log.exception("Không import được src.modeling.matching")
        return ""
    return SNAPSHOT


def _read_recall_dataset() -> RecallDataset:
    # TODO(TV3): thay bằng load_recall_dataset() của TV3 khi có; giữ nguyên kiểu trả về RecallDataset.
    folder = data_dir()
    frames, digest = {}, hashlib.sha1()
    for key, name in DATA_FILES.items():
        path = folder / name
        try:
            raw = path.read_bytes()
            df = pd.read_csv(path, dtype=str, keep_default_na=False, na_filter=False, encoding="utf-8-sig")
        except FileNotFoundError as exc:
            raise DataUnavailableError(f"Thiếu file dữ liệu: {path}") from exc
        except (OSError, ValueError, pd.errors.ParserError) as exc:
            raise DataUnavailableError(f"Không đọc được {path}: {exc}") from exc
        digest.update(raw)
        frames[key] = df.to_dict("records")
    snapshot = engine_snapshot()
    if not snapshot:
        raise DataUnavailableError("Không xác định được snapshot dữ liệu từ engine.")
    return RecallDataset(**frames, snapshot=snapshot, version=digest.hexdigest()[:10], source_dir=folder)


# --------------------------------------------------------------------------- Cache engine/matcher (1 lần/process)

_lock = threading.Lock()
_engine: Any = None
_dataset: RecallDataset | None = None
_matcher: Any = None


def _create_engine() -> Any:
    from src.modeling.ocr import RapidEngine

    return RapidEngine("cpu")


def get_engine() -> Any:
    global _engine
    if _engine is None:
        with _lock:
            if _engine is None:
                try:
                    _engine = _create_engine()
                except Exception as exc:  # thiếu rapidocr/onnxruntime, lỗi tải model...
                    log.exception("Không khởi tạo được OCR engine")
                    raise EngineUnavailableError(str(exc)) from exc
    return _engine


def get_dataset() -> RecallDataset:
    global _dataset
    if _dataset is None:
        with _lock:
            if _dataset is None:
                _dataset = _read_recall_dataset()
    return _dataset


def get_matcher() -> Any:
    global _matcher
    if _matcher is None:
        ds = get_dataset()
        with _lock:
            if _matcher is None:
                try:
                    from src.modeling.matching import RecallMatcher
                except Exception as exc:
                    raise DataUnavailableError(f"Không import được matcher: {exc}") from exc
                _matcher = RecallMatcher(ds.clean, ds.review, ds.supplement)
    return _matcher


def reset_caches() -> None:
    """Xóa engine/dữ liệu/matcher đã cache (dùng trong test hoặc khi đổi dữ liệu)."""
    global _engine, _dataset, _matcher
    with _lock:
        _engine = _dataset = _matcher = None


# --------------------------------------------------------------------------- Phiên kiểm tra (lưu tạm, theo id)


@dataclass
class Scan:
    """Kết quả một lần kiểm tra. Lưu trong Django cache, KHÔNG chứa ảnh."""

    id: str
    origin: str  # "ocr" | "manual"
    image_count: int
    ocr_lines: list[dict]
    fields: dict[str, dict]
    corrections: dict[str, str] = field(default_factory=dict)
    scope_verified: bool = False
    query: dict = field(default_factory=dict)
    decision: dict | None = None
    evidence: list[dict] = field(default_factory=list)
    candidates: list[dict] = field(default_factory=list)
    snapshot: str = ""
    data_version: str = ""
    ocr_runs: int = 0
    match_runs: int = 0
    updated_at: str = ""

    @property
    def raw_text(self) -> str:
        return "\n".join(str(line.get("text", "")) for line in self.ocr_lines)


def _ttl() -> int:
    return int(getattr(settings, "RECALLLENS_SCAN_TTL", 30 * 60))


def _key(scan_id: str) -> str:
    return f"scanner:scan:{scan_id}"


def save_scan(scan: Scan) -> None:
    scan.updated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    cache.set(_key(scan.id), scan, _ttl())


def get_scan(scan_id: str) -> Scan | None:
    return cache.get(_key(str(scan_id)))


def _enrich(rows: list[dict], ds: RecallDataset) -> list[dict]:
    index = ds.by_id()
    out = []
    for r in rows:
        full = index.get(r.get("record_id", ""), {})
        out.append({**{c: full.get(c, "") for c in EXTRA_EVIDENCE_COLS}, **r})
    return out


def _apply_decision(scan: Scan, query: dict, decision: dict, ds: RecallDataset) -> None:
    scan.query = query
    scan.decision = decision
    scan.evidence = _enrich(decision.get("evidence", []), ds)
    scan.candidates = _enrich(decision.get("candidates", []), ds)
    scan.snapshot = decision.get("snapshot") or ds.snapshot
    scan.data_version = ds.version
    scan.match_runs += 1


# --------------------------------------------------------------------------- API cho views


def analyze_upload(images: list) -> Scan:
    """OCR + trích xuất + đối sánh M2 lần đầu (chưa có xác minh của người dùng).

    ``images``: list ``PIL.Image`` của cùng một sản phẩm. Ảnh không được lưu.
    """
    ds = get_dataset()
    matcher = get_matcher()
    engine = get_engine()
    variant = getattr(settings, "RECALLLENS_OCR_VARIANT", "original")
    from src.modeling.pipeline import analyze_images

    try:
        result = analyze_images(engine, matcher, images, variant)
    except Exception as exc:  # lỗi OCR/inference: không được trả NOT_MATCHED
        log.exception("analyze_images thất bại")
        raise ProcessingError(str(exc)) from exc

    scan = Scan(id=uuid.uuid4().hex, origin="ocr", image_count=len(images),
                ocr_lines=result["ocr_lines"], fields=result["fields"], ocr_runs=1)
    _apply_decision(scan, result["query"], result["decision"], ds)
    save_scan(scan)
    return scan


def _match(fields: dict, corrections: dict[str, str], scope_verified: bool, manual: bool) -> tuple[dict, dict]:
    from src.modeling.extraction import to_query

    query = to_query(fields, corrections, scope_verified)
    if manual:
        query["input_source"] = "USER_INPUT"  # không phải OCR; matcher chỉ xét giá trị 'OCR'
    try:
        decision = get_matcher().match(query, METHOD)
    except ScannerServiceError:
        raise
    except Exception as exc:
        log.exception("Matcher lỗi")
        raise ProcessingError(str(exc), "Lỗi khi đối chiếu dữ liệu. Vui lòng thử lại.") from exc
    return query, decision


def rematch(scan: Scan, corrections: dict[str, str], scope_verified: bool) -> Scan:
    """Đối sánh lại với thông tin người dùng sửa/xác nhận. KHÔNG chạy lại OCR."""
    ds = get_dataset()
    query, decision = _match(scan.fields, corrections, scope_verified, manual=scan.origin == "manual")
    scan.corrections = dict(corrections)
    scan.scope_verified = bool(scope_verified)
    _apply_decision(scan, query, decision, ds)
    save_scan(scan)
    return scan


def manual_lookup(corrections: dict[str, str], scope_verified: bool) -> Scan:
    """Tra cứu thủ công (FR09): cùng M2, không có ảnh/OCR."""
    from src.modeling.extraction import extract

    scan = Scan(id=uuid.uuid4().hex, origin="manual", image_count=0, ocr_lines=[], fields=extract([]))
    return rematch(scan, corrections, scope_verified)
