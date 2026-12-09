"""Nghiệp vụ của scanner: lượt kiểm tra (review) trong session, ảnh tạm, danh mục thu hồi.

KHÔNG import ``src``. Mọi lời gọi engine/dữ liệu đi qua ``engine_client`` (AGENTS.md mục 6).

- **Review** (một lượt kiểm tra) sống trong session Django: ``fields``, ``ocr_lines`` tối thiểu, tên file ảnh
  tạm, giá trị người dùng sửa, ba cờ xác nhận và decision gần nhất. Không lưu DB.
- **Ảnh tạm** nằm ở ``RECALLLENS_TMP_DIR/<review_id>/``: ảnh gốc (để chụp thêm thì OCR lại) và bản xem trước
  JPEG thu nhỏ. Xóa khi hết TTL (``RECALLLENS_UPLOAD_TTL_MIN``), khi review bị bỏ, hoặc khi người dùng xóa.
- Lỗi kỹ thuật là ``EngineError`` (từ ``engine_client``), KHÔNG BAO GIỜ thành NOT_MATCHED.
"""

from __future__ import annotations

import re
import shutil
import time
import unicodedata
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageOps

from . import engine_client
from . import presentation as P

FIELDS = ("product_name", "batch_number", "manufacture_date", "expiry_date", "package_size", "manufacturer")
# Cột hồ sơ bổ sung vào evidence (decision chỉ trả 16 cột hợp đồng).
EXTRA_EVIDENCE_COLS = ("issuing_authority", "notice_date", "notice_date_norm", "notice_month", "recall_type",
                       "secondary_source_url", "verification_note", "quality_flag")
PREVIEW_MAX_SIDE = 1280
# Trường có thể điền từ một dòng OCR trên trang xác minh.
FILLABLE_FIELDS = ("product_name", "batch_number", "manufacture_date", "expiry_date", "package_size")
SESSION_KEY = "scanner_reviews"
SESSION_LIMIT = 5  # số review giữ trong một session; review cũ hơn bị xóa kèm ảnh tạm

_EXT = {"JPEG": ".jpg", "MPO": ".jpg", "PNG": ".png", "WEBP": ".webp"}


# --------------------------------------------------------------------------- Cấu hình (settings của TV3)


def max_images() -> int:
    return int(getattr(settings, "RECALLLENS_MAX_IMAGES", 4))


def max_image_bytes() -> int:
    return int(getattr(settings, "RECALLLENS_MAX_IMAGE_MB", 10)) * 1024 * 1024


def ttl_seconds() -> int:
    return int(getattr(settings, "RECALLLENS_UPLOAD_TTL_MIN", 15)) * 60


def tmp_root() -> Path:
    return Path(getattr(settings, "RECALLLENS_TMP_DIR", settings.REPO_ROOT / "tmp" / "uploads"))


def review_dir(review_id: str) -> Path:
    return tmp_root() / review_id


def data_label() -> str:
    """Nhãn dữ liệu cho chân trang và thông điệp bắt buộc: ngày ISO nếu có, không thì phiên bản."""
    return P.data_label(engine_client.dataset_version())


# --------------------------------------------------------------------------- Review


@dataclass
class ScanImage:
    """Ảnh tạm của một review: tên file trong ``review_dir`` và kích thước hệ tọa độ polygon OCR."""

    index: int
    name: str  # ảnh gốc, dùng để OCR lại khi chụp thêm
    preview: str  # JPEG <= 1280 px, EXIF đã xoay
    preview_size: tuple[int, int]
    ocr_size: tuple[int, int]  # polygon OCR tính theo ảnh đã xoay EXIF


@dataclass
class UploadedImage:
    """Ảnh đã qua kiểm tra của Form: nội dung gốc + bản PIL đã giải mã."""

    name: str
    data: bytes
    format: str
    image: Image.Image


@dataclass
class Scan:
    """Một lượt kiểm tra. Lưu trong session (JSON), không lưu DB."""

    id: str
    origin: str  # "ocr" | "manual"
    ocr_lines: list[dict]
    fields: dict[str, dict]
    images: list[ScanImage] = field(default_factory=list)
    ocr_seconds: float = 0.0
    corrections: dict[str, str] = field(default_factory=dict)
    confirmations: dict[str, bool] = field(default_factory=dict)
    decision: dict | None = None
    evidence: list[dict] = field(default_factory=list)
    candidates: list[dict] = field(default_factory=list)
    snapshot: str = ""
    data_version: str = ""
    mock: bool = False
    ocr_runs: int = 0  # số lần gọi extract_images
    match_runs: int = 0
    created_at: float = 0.0
    updated_at: float = 0.0

    @property
    def image_count(self) -> int:
        return len(self.images)

    @property
    def remaining_images(self) -> int:
        return max(0, max_images() - len(self.images)) if self.origin == "ocr" else 0

    @property
    def raw_text(self) -> str:
        return "\n".join(str(line.get("text", "")) for line in self.ocr_lines)

    @property
    def scope_verified(self) -> bool:
        return bool(self.confirmations.get("scope_verified"))

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Scan":
        images = [ScanImage(**{**i, "preview_size": tuple(i["preview_size"]), "ocr_size": tuple(i["ocr_size"])})
                  for i in data.get("images", [])]
        return cls(**{**data, "images": images})


def empty_fields() -> dict[str, dict]:
    """6 trường rỗng (state MISSING) cho tra cứu thủ công: người dùng điền qua ``corrections``."""
    fields = {k: {"value": "", "state": "MISSING", "raw": [], "candidates": [], "source": "OCR"} for k in FIELDS}
    fields["product_name"]["suggestions"] = []
    return fields


# --------------------------------------------------------------------------- Lưu review trong session


def _expired(scan: Scan) -> bool:
    return time.time() - (scan.updated_at or scan.created_at) > ttl_seconds()


def discard_scan(session, review_id: str) -> None:
    reviews = dict(session.get(SESSION_KEY, {}))
    if reviews.pop(review_id, None) is not None:
        session[SESSION_KEY] = reviews
    shutil.rmtree(review_dir(review_id), ignore_errors=True)


def save_scan(session, scan: Scan) -> None:
    scan.updated_at = time.time()
    reviews = dict(session.get(SESSION_KEY, {}))
    reviews[scan.id] = scan.to_dict()
    if scan.origin == "ocr":
        review_dir(scan.id).mkdir(parents=True, exist_ok=True)
        Path(review_dir(scan.id)).touch()  # gia hạn TTL của thư mục ảnh tạm
    for old_id in sorted(reviews, key=lambda i: reviews[i].get("created_at", 0))[:-SESSION_LIMIT]:
        reviews.pop(old_id)
        shutil.rmtree(review_dir(old_id), ignore_errors=True)
    session[SESSION_KEY] = reviews


def load_scan(session, review_id: str) -> Scan | None:
    """Review của chính session này; hết TTL thì xóa kèm ảnh tạm và coi như không tồn tại."""
    data = session.get(SESSION_KEY, {}).get(review_id)
    if data is None:
        return None
    scan = Scan.from_dict(data)
    if _expired(scan):
        discard_scan(session, review_id)
        return None
    return scan


def purge_expired_dirs() -> int:
    """Xóa thư mục ảnh tạm quá TTL (kể cả review không còn trong session nào). Trả số thư mục đã xóa."""
    root, removed = tmp_root(), 0
    if not root.is_dir():
        return 0
    cutoff = time.time() - ttl_seconds()
    for entry in root.iterdir():
        if entry.is_dir() and entry.stat().st_mtime < cutoff:
            shutil.rmtree(entry, ignore_errors=True)
            removed += 1
    return removed


def preview_path(scan: Scan, index: int) -> Path | None:
    image = next((i for i in scan.images if i.index == index), None)
    if image is None:
        return None
    path = review_dir(scan.id) / image.preview
    return path if path.is_file() else None


# --------------------------------------------------------------------------- Ảnh tạm


def _store_images(folder: Path, uploads: list[UploadedImage], start: int) -> list[ScanImage]:
    entries = []
    for offset, up in enumerate(uploads):
        index = start + offset
        name = f"img_{index}{_EXT.get(up.format, '.img')}"
        (folder / name).write_bytes(up.data)
        rotated = ImageOps.exif_transpose(up.image).convert("RGB")
        small = rotated.copy()
        small.thumbnail((PREVIEW_MAX_SIDE, PREVIEW_MAX_SIDE), Image.Resampling.LANCZOS)
        preview = f"preview_{index}.jpg"
        small.save(folder / preview, "JPEG", quality=80, optimize=True)
        entries.append(ScanImage(index, name, preview, small.size, rotated.size))
    return entries


def _open_stored(scan: Scan) -> list[Image.Image]:
    folder, out = review_dir(scan.id), []
    for image in scan.images:
        try:
            with Image.open(folder / image.name) as im:
                im.load()
                out.append(im.copy())
        except (OSError, ValueError) as exc:  # ảnh tạm đã bị xóa (hết TTL) hoặc hỏng
            raise engine_client.EngineError("INVALID_IMAGE", f"Không đọc được ảnh tạm {image.name}: {exc}") from exc
    return out


def _lines(result: dict) -> list[dict]:
    return [{"text": str(x.get("text", "")), "confidence": x.get("confidence"), "polygon": x.get("polygon") or [],
             "image_index": int(x.get("image_index", 0) or 0)} for x in result["ocr_lines"]]


# --------------------------------------------------------------------------- API cho views


def analyze_upload(uploads: list[UploadedImage]) -> Scan:
    """Lưu ảnh tạm, gọi ``extract_images``; trả review mới (chưa có decision). Lỗi thì xóa ảnh tạm."""
    purge_expired_dirs()
    review_id = uuid.uuid4().hex
    folder = review_dir(review_id)
    folder.mkdir(parents=True)
    try:
        images = _store_images(folder, uploads, 0)
        result = engine_client.extract_images([u.image for u in uploads])
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    now = time.time()
    return Scan(id=review_id, origin="ocr", ocr_lines=_lines(result), fields=result["fields"], images=images,
                ocr_seconds=float(result.get("seconds", 0.0)), mock=bool(result.get("mock")), ocr_runs=1,
                created_at=now, updated_at=now)


def add_images(scan: Scan, uploads: list[UploadedImage]) -> Scan:
    """Chụp thêm trong cùng review (tổng tối đa ``RECALLLENS_MAX_IMAGES``).

    Hợp đồng chỉ có ``extract_images(images)``, nên OCR lại TOÀN BỘ ảnh của review để trích xuất trên mọi dòng.
    Giữ giá trị người dùng đã sửa; bỏ decision và ba cờ xác nhận cũ (văn bản OCR đã đổi, người dùng phải xem
    lại rồi tự xác nhận)."""
    if scan.origin != "ocr":
        raise ValueError("Review tra cứu thủ công không có ảnh.")
    if len(uploads) > scan.remaining_images:
        raise ValueError(f"Chỉ còn được thêm {scan.remaining_images} ảnh.")
    folder = review_dir(scan.id)
    folder.mkdir(parents=True, exist_ok=True)
    new_entries = _store_images(folder, uploads, scan.image_count)
    try:
        result = engine_client.extract_images(_open_stored(scan) + [u.image for u in uploads])
    except BaseException:
        for entry in new_entries:
            (folder / entry.name).unlink(missing_ok=True)
            (folder / entry.preview).unlink(missing_ok=True)
        raise
    scan.images = scan.images + new_entries
    scan.ocr_lines = _lines(result)
    scan.fields = result["fields"]
    scan.ocr_seconds = round(scan.ocr_seconds + float(result.get("seconds", 0.0)), 2)
    scan.ocr_runs += 1
    scan.mock = bool(result.get("mock")) or scan.mock
    scan.confirmations, scan.decision, scan.evidence, scan.candidates = {}, None, [], []
    return scan


def _enrich(rows: list[dict], by_id: dict[str, dict]) -> list[dict]:
    out = []
    for r in rows:
        full = by_id.get(r.get("record_id", ""), {})
        out.append({**{c: full.get(c, "") for c in EXTRA_EVIDENCE_COLS}, **r})
    return out


def _confirmations(raw: dict | None) -> dict[str, bool]:
    return {k: (raw or {}).get(k) is True for k in ("identity_verified", "batch_verified", "scope_verified")}


def rematch(scan: Scan, corrections: dict[str, str], confirmations: dict[str, bool]) -> Scan:
    """Đối sánh lại với giá trị sửa và xác nhận của người dùng. KHÔNG chạy lại OCR."""
    dataset = engine_client.load_dataset()
    confirmations = _confirmations(confirmations)
    decision = engine_client.decide(scan.fields, corrections, confirmations, dataset,
                                    input_source="MANUAL" if scan.origin == "manual" else "OCR")
    by_id = {r["record_id"]: r for g in ("clean", "review", "supplement") for r in dataset[g]}
    scan.corrections = dict(corrections)
    scan.confirmations = confirmations
    scan.decision = decision
    scan.evidence = _enrich(decision.get("evidence", []), by_id)
    scan.candidates = _enrich(decision.get("candidates", []), by_id)
    snapshot = str(decision.get("snapshot") or "")
    scan.data_version = str(decision.get("dataset_version") or dataset.get("version") or "")
    scan.snapshot = snapshot if re.fullmatch(r"\d{4}-\d{2}-\d{2}", snapshot) else P.data_label(scan.data_version)
    scan.mock = bool(decision.get("mock")) or scan.mock
    scan.match_runs += 1
    return scan


def manual_lookup(corrections: dict[str, str], confirmations: dict[str, bool]) -> Scan:
    """Tra cứu thủ công (FR09): ``decide(..., input_source="MANUAL")``, không có ảnh/OCR."""
    now = time.time()
    scan = Scan(id=uuid.uuid4().hex, origin="manual", ocr_lines=[], fields=empty_fields(),
                created_at=now, updated_at=now)
    return rematch(scan, corrections, confirmations)


# --------------------------------------------------------------------------- Dòng OCR -> giá trị điền

_LABEL_PREFIX = re.compile(r"^[^:：#]{1,40}[:：#]\s*")
_DATE_DMY = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)")
_DATE_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")


def _iso_date(text: str) -> str:
    """Ngày trong chuỗi -> ``YYYY-MM-DD``; rỗng nếu không có ngày hợp lệ (không đoán ngày tháng khuyết)."""
    for pattern, order in ((_DATE_ISO, "ymd"), (_DATE_DMY, "dmy")):
        m = pattern.search(text)
        if not m:
            continue
        parts = dict(zip(order, (int(g) for g in m.groups())))
        year = parts["y"] + 2000 if parts["y"] < 100 else parts["y"]
        try:
            return date(year, parts["m"], parts["d"]).isoformat()
        except ValueError:
            return ""
    return ""


def _fill_values(index: int, text: str, fields: dict) -> dict[str, str]:
    """Giá trị điền vào từng ô nếu người dùng chọn dòng này. Ưu tiên ứng viên do engine trích xuất từ chính
    dòng đó; không có thì dùng chữ sau nhãn (ngày: chỉ khi parse được). Người dùng vẫn phải đối chiếu."""
    stripped = _LABEL_PREFIX.sub("", text).strip() or text
    fill = {}
    for key in FILLABLE_FIELDS:
        value = next((str(c.get("value") or "") for c in (fields.get(key) or {}).get("candidates") or []
                      if c.get("line_index") == index and c.get("value")), "")
        if not value:
            value = _iso_date(stripped) if key in ("manufacture_date", "expiry_date") else stripped
        fill[key] = value
    return fill


def ocr_line_options(scan: Scan) -> list[dict]:
    """Mỗi dòng OCR -> polygon, vai trò hiện tại (dòng đang cấp giá trị cho trường nào) và giá trị điền."""
    roles: dict[int, list[str]] = {}
    for key, f in scan.fields.items():
        for c in f.get("candidates") or []:
            if isinstance(c.get("line_index"), int):
                roles.setdefault(c["line_index"], []).append(key)
    suggested = set((scan.fields.get("product_name") or {}).get("suggestions") or [])

    out = []
    for i, line in enumerate(scan.ocr_lines):
        text = str(line.get("text", "")).strip()
        try:
            points = " ".join(f"{float(x):.1f},{float(y):.1f}" for x, y in line.get("polygon") or [])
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
            "fill": _fill_values(i, text, scan.fields),
        })
    return out


# --------------------------------------------------------------------------- Danh mục thu hồi (đọc)
# TODO(T3.06): chuyển sang read service của Tây (list_records/get_record) khi có; hiện đọc qua
# engine_client.load_dataset() (RECALLLENS_DATASET=csv|db), không đọc CSV trực tiếp.

GROUPS = ("clean", "review", "supplement")
_catalog: tuple[str, list[dict]] | None = None


def _fold(value: str) -> str:
    return unicodedata.normalize("NFC", value or "").casefold()


def recall_records() -> list[dict]:
    """Mọi dòng hồ sơ (3 nhóm), thêm khóa ``group``. Mã lô giữ nguyên chuỗi gốc."""
    global _catalog
    ds = engine_client.load_dataset()
    version = str(ds.get("version", ""))
    if _catalog is None or _catalog[0] != version:
        _catalog = (version, [dict(r, group=g) for g in GROUPS for r in ds[g]])
    return _catalog[1]


def reset_caches() -> None:
    global _catalog
    _catalog = None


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
    rows = recall_records()
    by_group = {g: [r for r in rows if r["group"] == g] for g in GROUPS}
    supp_scope = [r.get("recall_scope") for r in by_group["supplement"]]
    authorities: dict[str, int] = {}
    for r in rows:
        a = r.get("issuing_authority") or "Không nêu"
        authorities[a] = authorities.get(a, 0) + 1
    version = _catalog[0] if _catalog else ""
    return {
        "batch_rows": len(by_group["clean"]) + len(by_group["review"]),
        "clean_rows": len(by_group["clean"]),
        "review_rows": len(by_group["review"]),
        "all_batches_rows": supp_scope.count("ALL_BATCHES"),
        "conditional_rows": supp_scope.count("CONDITIONAL"),
        "notices": len({r.get("recall_id") for r in rows} - {""}),
        "snapshot": P.data_label(version),
        "version": version,
        "authorities": sorted(authorities.items(), key=lambda kv: (-kv[1], kv[0])),
    }
