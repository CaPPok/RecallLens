"""Lớp nối DUY NHẤT giữa web (scanner) và engine/dữ liệu trong ``src/``.

Không module nào khác của web import ``src``. Chữ ký engine đang bọc (xem src/):

- ``src.modeling.ocr.RapidEngine(device='cpu')``;
  ``recognize_image(engine, image, variant='original')`` -> ``[{'text', 'confidence', 'polygon'}]``
- ``src.modeling.extraction.extract(lines)`` -> fields;
  ``to_query(fields, corrections=None, scope_verified=False)`` -> query
- ``src.modeling.matching.RecallMatcher(clean, review, supplement)``;
  ``.match(query, method='M2')`` -> ``{'method', 'status', 'reason', 'snapshot',
  'evidence', 'candidates', 'disclaimer'}``
- ``src.preprocessing.image_preprocessing.variants(image)``; ``src.preprocessing.
  vifoodlabel_preprocessing.classify_date(value)`` -> ``(iso, state, fmt)``

``analyze_upload`` làm đúng các bước của ``src.modeling.pipeline.analyze_images``
(recognize_image từng ảnh -> extract -> to_query -> match M2) nhưng gọi OCR theo từng
ảnh, để đo thời gian và để "chụp thêm" chỉ OCR ảnh mới.

Lỗi kỹ thuật luôn raise ``ScannerServiceError`` (và lớp con), KHÔNG BAO GIỜ được
biến thành NOT_MATCHED.
"""

from __future__ import annotations

import hashlib
import io
import logging
import re
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings
from django.core.cache import cache
from PIL import Image, ImageOps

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
MAX_IMAGES = 4
PREVIEW_MAX_SIDE = 1280
# Trường có thể điền từ một dòng OCR trên trang xác minh.
FILLABLE_FIELDS = ("product_name", "batch_number", "manufacture_date", "expiry_date", "package_size")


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
class ScanImage:
    """Ảnh xem trước (JPEG thu nhỏ) + kích thước hệ tọa độ polygon OCR. Chỉ sống trong cache."""

    index: int
    preview: bytes
    preview_size: tuple[int, int]
    ocr_size: tuple[int, int]  # (w, h) của ảnh đưa vào OCR: polygon tính theo hệ tọa độ này
    seconds: float


@dataclass
class Scan:
    """Kết quả một lần kiểm tra. Lưu trong Django cache (TTL), không ghi ra đĩa."""

    id: str
    origin: str  # "ocr" | "manual"
    image_count: int
    ocr_lines: list[dict]
    fields: dict[str, dict]
    images: list[ScanImage] = field(default_factory=list)
    corrections: dict[str, str] = field(default_factory=dict)
    scope_verified: bool = False
    query: dict = field(default_factory=dict)
    decision: dict | None = None
    evidence: list[dict] = field(default_factory=list)
    candidates: list[dict] = field(default_factory=list)
    snapshot: str = ""
    data_version: str = ""
    ocr_runs: int = 0  # số lần gọi OCR cho một ảnh
    match_runs: int = 0
    updated_at: str = ""

    @property
    def raw_text(self) -> str:
        return "\n".join(str(line.get("text", "")) for line in self.ocr_lines)

    @property
    def ocr_seconds(self) -> float:
        return round(sum(i.seconds for i in self.images), 2)

    @property
    def remaining_images(self) -> int:
        return max(0, MAX_IMAGES - self.image_count)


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


# --------------------------------------------------------------------------- OCR


def _variant() -> str:
    return getattr(settings, "RECALLLENS_OCR_VARIANT", "original")


def _preview(image: Image.Image) -> tuple[bytes, tuple[int, int], tuple[int, int]]:
    """JPEG xoay theo EXIF, cạnh dài <= PREVIEW_MAX_SIDE; trả kèm kích thước hệ tọa độ OCR."""
    rotated = ImageOps.exif_transpose(image).convert("RGB")
    variant = _variant()
    if variant == "original":
        ocr_size = rotated.size  # giống variants()['original']
    else:
        from src.preprocessing.image_preprocessing import variants

        arr = variants(image)[variant]
        ocr_size = (int(arr.shape[1]), int(arr.shape[0]))
    small = rotated.copy()
    small.thumbnail((PREVIEW_MAX_SIDE, PREVIEW_MAX_SIDE), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=80, optimize=True)
    return buf.getvalue(), small.size, ocr_size


def _ocr_images(images: list, start_index: int) -> tuple[list[dict], list[ScanImage]]:
    """OCR từng ảnh bằng ``recognize_image``; image_index tiếp nối từ ``start_index``."""
    engine = get_engine()
    from src.modeling.ocr import recognize_image

    lines, entries = [], []
    for offset, im in enumerate(images):
        idx = start_index + offset
        try:
            t0 = time.perf_counter()
            found = recognize_image(engine, im, _variant())
            seconds = time.perf_counter() - t0
            preview, preview_size, ocr_size = _preview(im)
        except ScannerServiceError:
            raise
        except Exception as exc:  # lỗi OCR/inference: không được trả NOT_MATCHED
            log.exception("OCR thất bại ở ảnh %s", idx)
            raise ProcessingError(str(exc)) from exc
        lines += [dict(line, image_index=idx) for line in found]
        entries.append(ScanImage(idx, preview, preview_size, ocr_size, round(seconds, 3)))
    return lines, entries


def _extract(lines: list[dict]) -> dict:
    from src.modeling.extraction import extract

    return extract(lines)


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


# --------------------------------------------------------------------------- API cho views


def analyze_upload(images: list) -> Scan:
    """OCR từng ảnh + trích xuất + đối sánh M2 lần đầu (chưa có xác minh của người dùng)."""
    ds = get_dataset()
    get_matcher()
    lines, entries = _ocr_images(images, 0)
    fields = _extract(lines)
    scan = Scan(id=uuid.uuid4().hex, origin="ocr", image_count=len(entries), ocr_lines=lines,
                fields=fields, images=entries, ocr_runs=len(entries))
    query, decision = _match(fields, {}, False, manual=False)
    _apply_decision(scan, query, decision, ds)
    save_scan(scan)
    return scan


def add_images(scan: Scan, images: list) -> Scan:
    """Chụp thêm trong cùng phiên: chỉ OCR ảnh mới, trích xuất lại trên toàn bộ dòng,
    giữ nguyên giá trị người dùng đã sửa/xác nhận và xác nhận phạm vi, rồi đối sánh lại."""
    if scan.origin != "ocr":
        raise ValueError("Phiên tra cứu thủ công không có ảnh.")
    if len(images) > scan.remaining_images:
        raise ValueError(f"Chỉ còn được thêm {scan.remaining_images} ảnh.")
    ds = get_dataset()
    lines, entries = _ocr_images(images, scan.image_count)
    scan.ocr_lines = scan.ocr_lines + lines
    scan.images = scan.images + entries
    scan.image_count += len(entries)
    scan.ocr_runs += len(entries)
    scan.fields = _extract(scan.ocr_lines)
    query, decision = _match(scan.fields, scan.corrections, scan.scope_verified, manual=False)
    _apply_decision(scan, query, decision, ds)
    save_scan(scan)
    return scan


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
    scan = Scan(id=uuid.uuid4().hex, origin="manual", image_count=0, ocr_lines=[], fields=_extract([]))
    return rematch(scan, corrections, scope_verified)


_LABEL_PREFIX = re.compile(r"^[^:：#]{1,40}[:：#]\s*")


def ocr_line_options(scan: Scan) -> list[dict]:
    """Mỗi dòng OCR -> polygon, vai trò hiện tại (dòng đang cấp giá trị cho trường nào)
    và giá trị gợi ý nếu người dùng chọn điền dòng đó vào từng trường."""
    from src.preprocessing.vifoodlabel_preprocessing import classify_date

    roles: dict[int, list[str]] = {}
    for key, f in scan.fields.items():
        for c in f.get("candidates") or []:
            if isinstance(c.get("line_index"), int):
                roles.setdefault(c["line_index"], []).append(key)
    suggested = set((scan.fields.get("product_name") or {}).get("suggestions") or [])

    out = []
    for i, line in enumerate(scan.ocr_lines):
        text = str(line.get("text", "")).strip()
        parsed = _extract([line])
        stripped = _LABEL_PREFIX.sub("", text).strip() or text
        fill = {}
        for key in FILLABLE_FIELDS:
            value = (parsed.get(key) or {}).get("value") or ""
            if not value:
                value = classify_date(stripped)[0] if key in ("manufacture_date", "expiry_date") else stripped
            fill[key] = value
        poly = line.get("polygon") or []
        try:
            points = " ".join(f"{float(x):.1f},{float(y):.1f}" for x, y in poly)
        except (TypeError, ValueError):
            points = ""
        out.append({
            "index": i,
            "image_index": int(line.get("image_index", 0) or 0),
            "text": text,
            "confidence": line.get("confidence"),
            "points": points,
            "roles": roles.get(i, []),
            "suggested": text in suggested,
            "fill": fill,
        })
    return out


# --------------------------------------------------------------------------- Danh mục thu hồi (đọc)
# TODO(TV3): chuyển sang read service của app recalls khi có; giữ nguyên kiểu trả về (list dict chuỗi).

GROUPS = ("clean", "review", "supplement")
_catalog: tuple[str, list[dict]] | None = None


def _fold(value: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFC", value or "").casefold()


def recall_records() -> list[dict]:
    """Mọi dòng hồ sơ (3 nhóm), thêm khóa ``group``. Mã lô giữ nguyên chuỗi gốc."""
    global _catalog
    ds = get_dataset()
    if _catalog is None or _catalog[0] != ds.version:
        rows = [dict(r, group=g) for g in GROUPS for r in getattr(ds, g)]
        _catalog = (ds.version, rows)
    return _catalog[1]


def find_recall(record_id: str) -> dict | None:
    return next((r for r in recall_records() if r.get("record_id") == record_id), None)


def search_recalls(query: str = "", groups=(), scopes=(), authorities=()) -> list[dict]:
    """Tìm không phân biệt hoa/thường trong tên, mã lô, số văn bản (so khớp chuỗi con,
    không ép kiểu số nên "0725" không khớp với "725" đứng riêng)."""
    q = _fold(query.strip())
    out = []
    for r in recall_records():
        if groups and r["group"] not in groups:
            continue
        if scopes and r.get("recall_scope") not in scopes:
            continue
        if authorities and r.get("issuing_authority") not in authorities:
            continue
        if q and not any(q in _fold(r.get(c, "")) for c in ("product_name", "batch_number", "document_number")):
            continue
        out.append(r)
    return out


def related_recalls(record: dict) -> dict[str, list[dict]]:
    rid, pkey, bkey = record.get("record_id"), record.get("product_key"), record.get("batch_key")
    others = [r for r in recall_records() if r.get("record_id") != rid]
    return {
        "same_name": [r for r in others if pkey and r.get("product_key") == pkey],
        "same_batch": [r for r in others if bkey and r.get("batch_key") == bkey],
    }


def recall_facets() -> dict[str, list[str]]:
    rows = recall_records()
    return {
        "scopes": sorted({r.get("recall_scope", "") for r in rows} - {""}),
        "authorities": sorted({r.get("issuing_authority", "") for r in rows} - {""}),
    }


def recall_stats() -> dict:
    ds = get_dataset()
    supp_scope = [r.get("recall_scope") for r in ds.supplement]
    authorities: dict[str, int] = {}
    for r in recall_records():
        a = r.get("issuing_authority") or "Không nêu"
        authorities[a] = authorities.get(a, 0) + 1
    return {
        "batch_rows": len(ds.clean) + len(ds.review),
        "clean_rows": len(ds.clean),
        "review_rows": len(ds.review),
        "all_batches_rows": supp_scope.count("ALL_BATCHES"),
        "conditional_rows": supp_scope.count("CONDITIONAL"),
        "notices": len({r.get("recall_id") for r in recall_records()} - {""}),
        "snapshot": ds.snapshot,
        "version": ds.version,
        "authorities": sorted(authorities.items(), key=lambda kv: (-kv[1], kv[0])),
    }
