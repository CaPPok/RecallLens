"""Nghiệp vụ của scanner: lượt kiểm tra (review) trong session, ảnh tạm, danh mục thu hồi.

KHÔNG import ``src``. Mọi lời gọi engine/dữ liệu đi qua ``engine_client`` (AGENTS.md mục 6).

- **Review** (một lượt kiểm tra) sống trong session Django: ``fields``, ``ocr_lines`` tối thiểu, tên file ảnh
  tạm, giá trị người dùng sửa, ba cờ xác nhận và decision gần nhất. Không lưu DB.
- **Ảnh tạm** nằm ở ``RECALLLENS_TMP_DIR/<review_id>/``: ảnh gốc (để chụp thêm thì OCR lại) và bản xem trước
  JPEG thu nhỏ. Xóa khi hết TTL (``RECALLLENS_UPLOAD_TTL_MIN``), khi review bị bỏ, hoặc khi người dùng xóa.
- Lỗi kỹ thuật là ``EngineError`` (từ ``engine_client``), KHÔNG BAO GIỜ thành NOT_MATCHED.
"""

from __future__ import annotations

import logging
import re
import shutil
import time
import unicodedata
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageOps

from . import engine_client
from . import messages as P
from .engine_client import EngineError

log = logging.getLogger(__name__)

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
    """Nhãn dữ liệu DUY NHẤT cho dải trạng thái, chân trang, ô số liệu và thông điệp bắt buộc: ngày ISO nếu có,
    không thì phiên bản. Engine chưa cho được phiên bản (ví dụ real + csv khi thiếu bộ nạp CSV) thì dùng snapshot
    của DB mà danh mục đang đọc, để một trang không hiện hai giá trị khác nhau (rà soát 10/12)."""
    label = P.data_label(engine_client.dataset_version())
    if label:
        return label
    try:
        return catalog_snapshot()
    except Exception:  # noqa: BLE001 - nhãn chân trang không được làm hỏng trang
        return ""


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
    # Hợp đồng v0.8 (mục 4.8): xác nhận gắn với giá trị đã xem (identity_value/batch_value) và câu trả lời phạm vi
    # gắn với một hồ sơ + phiên bản dữ liệu ("scope"). Cờ gửi engine được tính lại ở mỗi lần đối chiếu.
    confirmations: dict = field(default_factory=dict)
    decision: dict | None = None
    evidence: list[dict] = field(default_factory=list)
    candidates: list[dict] = field(default_factory=list)
    batch_references: list[dict] = field(default_factory=list)  # hồ sơ cùng số lô, chỉ tham khảo (hợp đồng 4.7)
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
    def scope_answer(self) -> dict | None:
        """Câu trả lời phạm vi đang dùng ({"record_id", "dataset_version", "answer"}) hoặc None."""
        raw = self.confirmations.get("scope")
        return raw if isinstance(raw, dict) else None

    @property
    def scope_verified(self) -> bool:
        """Người dùng đã trả lời «Phù hợp» cho phạm vi của hồ sơ đang hiện (chỉ để hiển thị)."""
        return (self.scope_answer or {}).get("answer") == "APPLIES"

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
    scan.batch_references = []
    return scan


def _enrich(rows: list[dict], by_id: dict[str, dict]) -> list[dict]:
    out = []
    for r in rows:
        full = by_id.get(r.get("record_id", ""), {})
        out.append({**{c: full.get(c, "") for c in EXTRA_EVIDENCE_COLS}, **r})
    return out


_BOUND = (("identity_verified", "identity_value", "product_name"), ("batch_verified", "batch_value", "batch_number"))


def _value(fields: dict, corrections: dict, key: str) -> str:
    """Giá trị sẽ dùng để đối chiếu: giá trị người dùng nhập/sửa, không có thì giá trị OCR."""
    if key in corrections:
        return str(corrections.get(key) or "").strip()
    f = fields.get(key) or {}
    # Như engine (hàm tạo truy vấn): giá trị OCR chỉ được dùng khi trạng thái AVAILABLE.
    return str(f.get("value") or "").strip() if f.get("state") == "AVAILABLE" else ""


def _confirmations(raw: dict | None, fields: dict, corrections: dict) -> tuple[dict, dict]:
    """Xác nhận lưu trong phiên và cờ gửi engine (hợp đồng v0.8, mục 4.8).

    Một cờ chỉ bật khi người dùng đã bấm xác nhận (bool True), có giá trị đã xem, và giá trị đó vẫn đúng bằng giá
    trị đang dùng. Đổi tên hoặc mã lô sau khi xác nhận thì xác nhận cũ không còn hiệu lực. Phạm vi không bao giờ
    là cờ: chỉ là câu trả lời gắn hồ sơ + phiên bản dữ liệu, engine tự bỏ câu trả lời cũ.
    Output: (stored, engine_confirmations)."""
    raw = raw or {}
    stored, engine = {}, {"scope_verified": False}
    for flag, value_key, field_key in _BOUND:
        seen = str(raw.get(value_key) or "").strip()
        ok = raw.get(flag) is True and bool(seen) and seen == _value(fields, corrections, field_key)
        stored[flag], stored[value_key], engine[flag] = ok, seen if ok else "", ok
    scope = raw.get("scope")
    if isinstance(scope, dict):
        stored["scope"] = engine["scope"] = {k: str(scope.get(k) or "") for k in ("record_id", "dataset_version",
                                                                                   "answer")}
    return stored, engine


def rematch(scan: Scan, corrections: dict[str, str], confirmations: dict) -> Scan:
    """Đối sánh lại với giá trị sửa và xác nhận của người dùng. KHÔNG chạy lại OCR."""
    dataset = engine_client.load_dataset()
    stored, confirmations = _confirmations(confirmations, scan.fields, corrections)
    decision = engine_client.decide(scan.fields, corrections, confirmations, dataset,
                                    input_source="MANUAL" if scan.origin == "manual" else "OCR")
    by_id = {r["record_id"]: r for g in ("clean", "review", "supplement") for r in dataset[g]}
    scan.corrections = dict(corrections)
    scan.confirmations = stored
    scan.decision = decision
    scan.evidence = _enrich(decision.get("evidence", []), by_id)
    scan.candidates = _enrich(decision.get("candidates", []), by_id)
    scan.batch_references = _enrich(decision.get("batch_references", []), by_id)
    snapshot = str(decision.get("snapshot") or "")
    scan.data_version = str(decision.get("dataset_version") or dataset.get("version") or "")
    scan.snapshot = snapshot if re.fullmatch(r"\d{4}-\d{2}-\d{2}", snapshot) else P.data_label(scan.data_version)
    scan.mock = bool(decision.get("mock")) or scan.mock
    scan.match_runs += 1
    return scan


_names: tuple[str, list[str]] | None = None  # (version, tên sản phẩm duy nhất A-Z)


def product_names() -> list[str]:
    """Tên sản phẩm duy nhất (clean + review + supplement, bỏ rỗng, A-Z) cho ``<datalist>`` của /lookup/ (KI-12).

    Chỉ là gợi ý nhập liệu: không đổi trường nào khác, không tick xác nhận. Cache theo ``version`` của dữ liệu.
    Không đọc được dữ liệu thì trả danh sách rỗng (ô vẫn nhập tay được); lỗi kỹ thuật sẽ hiện thành thẻ lỗi khi
    người dùng bấm đối chiếu, không bao giờ thành kết quả.
    """
    global _names
    try:
        dataset = engine_client.load_dataset()
    except EngineError:
        log.warning("Không nạp được dữ liệu để gợi ý tên sản phẩm", exc_info=True)
        return []
    version = str(dataset.get("version", ""))
    if _names is not None and _names[0] == version:
        return _names[1]
    seen: dict[str, str] = {}
    for group in GROUPS:
        for row in dataset.get(group) or []:
            name = unicodedata.normalize("NFC", str(row.get("product_name") or "")).strip()
            if name:
                seen.setdefault(name, name)
    names = sorted(seen, key=lambda n: (_fold(n), n))
    _names = (version, names)
    return names


SCOPE_ASK_REASONS = P.SCOPE_ASK_REASONS


def _scope_record(scan: Scan) -> dict | None:
    """Hồ sơ duy nhất mà kết quả hiện tại cần phạm vi, hoặc None (không có, hoặc nhiều hồ sơ)."""
    decision = scan.decision or {}
    if decision.get("reason") not in SCOPE_ASK_REASONS or len(scan.evidence) != 1:
        return None
    return scan.evidence[0]


def scope_target(scan: Scan) -> dict | None:
    """Hồ sơ mà trang kết quả được HỎI phạm vi: đúng một hồ sơ, và hồ sơ nêu ít nhất một điều kiện để so với bao bì.

    Hồ sơ không nêu điều kiện nào (đơn vị, nhà sản xuất, địa bàn, quy cách) thì không hỏi: không có gì để người dùng
    đối chiếu, nên kết quả giữ cần xác minh (``scope_unanswerable``)."""
    record = _scope_record(scan)
    return record if record is not None and P.scope_question(record)["conditions"] else None


def scope_unanswerable(scan: Scan) -> dict | None:
    """Hồ sơ cần phạm vi nhưng không nêu điều kiện nào để hỏi; None trong mọi trường hợp khác."""
    record = _scope_record(scan)
    return record if record is not None and scope_target(scan) is None else None


def answer_scope(scan: Scan, record_id: str, dataset_version: str, answer: str) -> Scan:
    """Ghi câu trả lời phạm vi cho MỘT hồ sơ đang hiện rồi đối chiếu lại (mọi quy tắc khác chạy lại).

    Từ chối (ValueError) khi kết quả không hỏi phạm vi, hồ sơ hay phiên bản dữ liệu không khớp hồ sơ đang hiện, hoặc
    câu trả lời lạ: câu trả lời cũ không được dùng cho hồ sơ khác. Tên/mã lô vẫn kiểm tra lại theo giá trị đã xem."""
    target = scope_target(scan)
    if target is None or target.get("record_id") != record_id or dataset_version != scan.data_version:
        raise ValueError("Câu trả lời phạm vi không còn khớp hồ sơ đang hiển thị.")
    if answer not in engine_client.SCOPE_ANSWERS:
        raise ValueError("Câu trả lời phạm vi không hợp lệ.")
    confirmations = dict(scan.confirmations, scope=engine_client.scope_answer(record_id, dataset_version, answer))
    return rematch(scan, scan.corrections, confirmations)


def manual_lookup(corrections: dict[str, str], confirmations: dict) -> Scan:
    """Tra cứu thủ công (FR09): ``decide(..., input_source="MANUAL")``, không có ảnh/OCR."""
    now = time.time()
    scan = Scan(id=uuid.uuid4().hex, origin="manual", ocr_lines=[], fields=empty_fields(),
                created_at=now, updated_at=now)
    return rematch(scan, corrections, confirmations)


# --------------------------------------------------------------------------- Dòng OCR -> giá trị điền

_LABEL_PREFIX = re.compile(r"^[^:：#]{1,40}[:：#]\s*")


def _iso_date(text: str) -> str:
    """Ngày đầy đủ trong chuỗi -> ``YYYY-MM-DD`` theo ``engine_client.parse_date`` (dd/mm/yy[yy], dấu / . - cách
    hoặc viết liền); chỉ có tháng/năm, ngày không có thật hoặc không có ngày -> rỗng (không đoán ngày khuyết)."""
    parsed = engine_client.parse_date(text)
    return parsed.get("value", "") if parsed.get("precision") == "day" else ""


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


# Trạng thái trường mà ``candidates`` chỉ là gợi ý để bấm chọn (hợp đồng mục 3.2): không điền sẵn vào ô, không
# tick xác nhận, và dòng OCR của chúng không được tô như giá trị chính thức.
CANDIDATE_SUGGESTION_STATES = ("AMBIGUOUS", "REVIEW_UNPARSED")
TENTATIVE_STATE = "REVIEW_UNPARSED"


def ocr_line_options(scan: Scan) -> list[dict]:
    """Mỗi dòng OCR -> polygon, vai trò hiện tại (dòng đang cấp giá trị cho trường nào), trường mà dòng này chỉ là
    gợi ý chưa chắc (``tentative``, trường ``REVIEW_UNPARSED``) và giá trị điền."""
    roles: dict[int, list[str]] = {}
    tentative: dict[int, list[str]] = {}
    for key, f in scan.fields.items():
        target = tentative if f.get("state") == TENTATIVE_STATE else roles
        for c in f.get("candidates") or []:
            if isinstance(c.get("line_index"), int):
                target.setdefault(c["line_index"], []).append(key)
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
            "tentative": tentative.get(i, []),
            "suggested": text in suggested,
            "fill": _fill_values(i, text, scan.fields),
        })
    return out


# --------------------------------------------------------------------------- Danh mục thu hồi (đọc)
# Nguồn: read service của TV3 (``recalls.repository``: list_records, get_record, get_dataset_state), không đọc
# CSV hay ORM trực tiếp. Danh mục luôn đọc DB (đã ``import_recalls``), độc lập với ``RECALLLENS_ENGINE``.
# ``list_records`` chỉ lọc một giá trị và so ``icontains`` (SQLite không gập hoa/thường có dấu), nên app nạp
# toàn bộ dòng rút gọn một lần theo version rồi tìm/lọc nhiều giá trị trong bộ nhớ.

GROUPS = ("clean", "review", "supplement")
LIST_PAGE_SIZE = 100  # trần page_size của list_records
_catalog: tuple[str, list[dict]] | None = None  # (version_tag, dòng rút gọn)


def _fold(value: str) -> str:
    return unicodedata.normalize("NFC", value or "").casefold()


def _repository():
    from recalls import repository  # nạp lười: chỉ cần khi mở trang danh mục/trang chủ

    return repository


def _read(call):
    """Chạy một lệnh đọc DB; mọi exception thành ``EngineError("DATASET_LOAD_FAILED")`` (không bao giờ thành kết quả)."""
    try:
        return call(_repository())
    except EngineError:
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("Đọc danh mục thu hồi thất bại")
        raise EngineError("DATASET_LOAD_FAILED", f"{type(exc).__name__}: {exc}") from exc


def catalog_state() -> dict:
    """``get_dataset_state()``: ``snapshot_label``, ``version_tag``, ``counts``. DB rỗng là ``DATASET_EMPTY``."""
    state = _read(lambda repo: repo.get_dataset_state())
    if not state["counts"]["total"]:
        raise EngineError("DATASET_EMPTY", "Kho hồ sơ thu hồi đang trống. Chạy: python app/manage.py import_recalls")
    return state


def catalog_snapshot() -> str:
    """Nhãn snapshot của danh mục (ví dụ ``2026-12-06``), lấy từ DB chứ không từ engine."""
    state = catalog_state()
    return P.data_label(state["snapshot_label"] or state["version_tag"])


def recall_records() -> list[dict]:
    """Mọi dòng hồ sơ hiển thị được (3 nhóm, theo R5 của read service), thêm khóa ``group``.

    Chỉ có các cột của ``LIST_FIELDS``. Mã lô giữ nguyên chuỗi gốc. Cache theo ``version_tag`` nên sửa dữ liệu
    (version tăng) tự làm mới.
    """
    global _catalog
    tag = catalog_state()["version_tag"]
    if _catalog is None or _catalog[0] != tag:
        rows: list[dict] = []
        page = 1
        while True:
            chunk = _read(lambda repo, n=page: repo.list_records(page=n, page_size=LIST_PAGE_SIZE))
            for item in chunk["items"]:
                item = dict(item, group=item["source_group"])
                item.pop("id", None)  # khóa chính Django không ra khỏi lớp đọc
                rows.append(item)
            if not chunk["has_next"]:
                break
            page += 1
        _catalog = (tag, rows)
    return _catalog[1]


def reset_caches() -> None:
    global _catalog
    _catalog = None


def find_recall(record_id: str) -> dict | None:
    """Một hồ sơ đầy đủ theo ``record_id``. ``get_record`` coi chuỗi toàn số là khóa chính; không cho tra theo đó."""
    record_id = (record_id or "").strip()
    if not record_id or record_id.isdigit():
        return None
    catalog_state()  # DB rỗng/lỗi là EngineError, không phải 404
    record = _read(lambda repo: repo.get_record(record_id))
    if record is None:
        return None
    record = dict(record, group=record["source_group"])
    record.pop("id", None)
    return record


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
    """Hồ sơ khác cùng tên (so gập hoa/thường) hoặc cùng mã lô (so đúng chuỗi, không đổi O/0, I/1)."""
    rid, name, batch = record.get("record_id"), _fold(record.get("product_name", "")), record.get("batch_number", "")
    others = [r for r in recall_records() if r.get("record_id") != rid]
    return {
        "same_name": [r for r in others if name and _fold(r.get("product_name", "")) == name],
        "same_batch": [r for r in others if batch and r.get("batch_number") == batch],
    }


def recall_facets() -> dict[str, list[str]]:
    rows = recall_records()
    return {
        "scopes": sorted({r.get("recall_scope", "") for r in rows} - {""}),
        "authorities": sorted({r.get("issuing_authority", "") for r in rows} - {""}),
    }


def recall_stats() -> dict:
    rows = recall_records()
    state = catalog_state()
    counts = state["counts"]
    supp_scope = [r.get("recall_scope") for r in rows if r["group"] == "supplement"]
    authorities: dict[str, int] = {}
    for r in rows:
        a = r.get("issuing_authority") or "Không nêu"
        authorities[a] = authorities.get(a, 0) + 1
    return {
        "batch_rows": counts["clean"] + counts["review"],
        "clean_rows": counts["clean"],
        "review_rows": counts["review"],
        "all_batches_rows": supp_scope.count("ALL_BATCHES"),
        "conditional_rows": supp_scope.count("CONDITIONAL"),
        "notices": len({r.get("recall_id") for r in rows} - {""}),
        "snapshot": P.data_label(state["snapshot_label"] or state["version_tag"]),
        "version": state["version_tag"],
        "authorities": sorted(authorities.items(), key=lambda kv: (-kv[1], kv[0])),
    }
