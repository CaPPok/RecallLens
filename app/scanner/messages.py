"""MỌI chuỗi hiển thị tiếng Việt cho trạng thái/lý do/trường nằm ở đây (một chỗ duy nhất, AGENTS.md mục 6).

Quy tắc ngôn từ: không dùng "an toàn" cho NOT_MATCHED; không khẳng định thu hồi còn hiệu lực.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class StatusDisplay:
    code: str
    label: str  # nhãn ngắn trên badge
    headline: str  # câu chính của thẻ kết quả
    advice: str  # việc người dùng nên làm
    tone: str  # hậu tố class CSS: rl-status--<tone>
    icon: str


STATUS_DISPLAY: dict[str, StatusDisplay] = {
    "MATCHED": StatusDisplay(
        "MATCHED", "Khớp hồ sơ thu hồi",
        "Thông tin sản phẩm trùng với hồ sơ thu hồi đã công bố.",
        "Đọc văn bản nguồn bên dưới và làm theo hướng dẫn của cơ quan/đơn vị công bố; "
        "liên hệ nơi bán hoặc doanh nghiệp nếu cần.",
        "matched", "!",
    ),
    "NOT_MATCHED": StatusDisplay(
        "NOT_MATCHED", "Chưa thấy trong dữ liệu đã thu thập",
        "Chưa tìm thấy hồ sơ thu hồi trùng trong dữ liệu đã thu thập.",
        "Kết quả chỉ phản ánh dữ liệu đã thu thập. Nếu nghi ngờ, hãy kiểm tra thông báo mới từ cơ quan chức năng.",
        "not-matched", "i",
    ),
    "UNCERTAIN": StatusDisplay(
        "UNCERTAIN", "Cần xác minh",
        "Chưa đủ căn cứ để kết luận, cần kiểm tra thêm.",
        "Xem các trường cần kiểm tra, chụp thêm ảnh rõ hơn hoặc sửa/xác nhận thông tin rồi đối chiếu lại.",
        "uncertain", "?",
    ),
    "ERROR": StatusDisplay(
        "ERROR", "Lỗi kỹ thuật",
        "Chưa thể đối chiếu do lỗi kỹ thuật.",
        "Đây KHÔNG phải kết quả đối chiếu. Vui lòng thử lại sau.",
        "error", "×",
    ),
}


def status_display(code: str | None) -> StatusDisplay:
    return STATUS_DISPLAY.get(code or "", STATUS_DISPLAY["ERROR"])


DISCLAIMER_TEMPLATE = (
    "Đối chiếu với dữ liệu thu hồi đã thu thập đến {snapshot}. Kết quả chưa tìm thấy không xác nhận "
    "sản phẩm an toàn hoặc không thuộc thông báo mới. Vui lòng kiểm tra nguồn chính thức khi cần."
)


def format_date(iso: str) -> str:
    """'2026-12-06' -> '06/12/2026'; chuỗi khác giữ nguyên."""
    parts = (iso or "").split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return f"{parts[2]}/{parts[1]}/{parts[0]}"
    return iso or ""


DATE_FIELDS = ("manufacture_date", "expiry_date")


def display_value(key: str, value) -> str:
    """Giá trị trường để hiện trên giao diện: ngày ISO -> dd/mm/yyyy, trường khác giữ nguyên (mã lô là chuỗi,
    không bao giờ đổi dạng). Chỉ là hiển thị; giá trị gửi sang engine vẫn là ISO."""
    text = "" if value is None else str(value)
    return format_date(text) if key in DATE_FIELDS else text


def data_label(version: str) -> str:
    """Nhãn dữ liệu cho thông điệp bắt buộc: ngày ISO trong chuỗi phiên bản nếu có
    (``csv-2026-12-06`` -> ``2026-12-06``), không thì chính phiên bản; rỗng nếu chưa xác định."""
    match = re.search(r"\d{4}-\d{2}-\d{2}", version or "")
    return match.group(0) if match else (version or "")


# Lỗi kỹ thuật của engine/dữ liệu (EngineError.code, hợp đồng mục 6) -> (HTTP status, thông báo cho người dùng).
# Đây KHÔNG phải kết quả đối chiếu và không mang nhãn nào trong ba trạng thái.
ENGINE_ERRORS = {
    "INVALID_IMAGE": (400, "Không đọc được ảnh. Hãy chụp lại rõ hơn hoặc chọn ảnh JPEG/PNG/WEBP khác."),
    "OCR_FAILED": (500, "Không nhận dạng được chữ trên ảnh. Hãy chụp lại rõ hơn hoặc dùng Tra cứu thủ công."),
    "ARTIFACTS_MISSING": (503, "Bộ đối chiếu (engine) chưa được cài đặt trên máy chủ, nên cả quét ảnh lẫn tra cứu đều chưa chạy được."),
    "DATASET_EMPTY": (503, "Kho dữ liệu thu hồi đang trống, chưa thể đối chiếu."),
    "DATASET_INVALID": (503, "Dữ liệu thu hồi trên máy chủ không đúng định dạng, chưa thể đối chiếu."),
    "DATASET_LOAD_FAILED": (503, "Không đọc được dữ liệu thu hồi trên máy chủ, chưa thể đối chiếu."),
}


def engine_error_display(code: str) -> tuple[int, str]:
    return ENGINE_ERRORS.get(code, (500, "Đã xảy ra lỗi kỹ thuật khi xử lý. Vui lòng thử lại."))


DISCLAIMER_VERSION_PREFIX = "Đối chiếu với dữ liệu thu hồi phiên bản {snapshot}."


def disclaimer(snapshot: str) -> str:
    """Thông điệp bắt buộc. Nhãn là ngày ISO thì ghi "đã thu thập đến <ngày>"; là phiên bản (ví dụ dữ liệu mô phỏng
    ``fixture-1``) thì ghi "phiên bản <x>", để câu không đặt phiên bản vào chỗ của ngày."""
    label = format_date(snapshot)
    if label and not re.fullmatch(r"\d{2}/\d{2}/\d{4}", label):
        head, tail = DISCLAIMER_TEMPLATE.split(". ", 1)
        return DISCLAIMER_VERSION_PREFIX.format(snapshot=label) + " " + tail
    return DISCLAIMER_TEMPLATE.format(snapshot=label or "ngày chưa xác định")


FIELD_LABELS = {
    "product_name": "Tên sản phẩm",
    "batch_number": "Số lô",
    "manufacture_date": "Ngày sản xuất (NSX)",
    "expiry_date": "Hạn sử dụng (HSD)",
    "package_size": "Quy cách",
    "manufacturer": "Nhà sản xuất",
    "scope": "Phạm vi thông báo",
}

FIELD_STATES = {
    "AVAILABLE": ("Đọc được", "ok"),
    "MISSING": ("Không thấy", "missing"),
    "AMBIGUOUS": ("Nhiều giá trị, cần chọn", "warn"),
    "SUGGESTED": ("Gợi ý, cần xác nhận", "warn"),
    "REVIEW_UNPARSED": ("Thấy nhãn, chưa đọc được giá trị", "warn"),
    "INVALID_DATE": ("Ngày không hợp lệ", "warn"),
    "REFERENCE_ONLY": ("Chỉ có chỉ dẫn vị trí in", "warn"),
    "RELATIVE_DURATION": ("Hạn tính tương đối, không phải ngày", "warn"),
    "NOT_VISIBLE": ("Không nhìn thấy", "missing"),
}

VALUE_SOURCES = {"OCR": "OCR", "USER_INPUT": "Bạn nhập/sửa", "USER_CONFIRMED": "Bạn xác nhận", "": "Không có"}


def field_state(code: str) -> tuple[str, str]:
    return FIELD_STATES.get(code, (code or "Không rõ", "warn"))


@dataclass(frozen=True)
class ReasonDisplay:
    text: str
    check: tuple[str, ...] = ()  # trường cần kiểm tra (khóa trong FIELD_LABELS)


_ID = ("product_name", "batch_number")
_ATTR = ("manufacture_date", "expiry_date", "package_size")

REASONS: dict[str, ReasonDisplay] = {
    "MISSING_OR_UNVERIFIED_PRODUCT": ReasonDisplay("Chưa có tên sản phẩm đã xác nhận.", ("product_name",)),
    "NAME_ONLY_BASELINE": ReasonDisplay("Chỉ khớp theo tên (phương án nghiên cứu M0)."),
    "AMBIGUOUS_INPUT": ReasonDisplay("Tên hoặc số lô đọc được chưa rõ ràng (nhiều giá trị hoặc chỉ là gợi ý).", _ID),
    "MARKET_NOT_VERIFIED": ReasonDisplay("Thị trường không phải Việt Nam hoặc chưa được xác minh."),
    "CONDITIONAL_SCOPE_REVIEW": ReasonDisplay(
        "Tên trùng hồ sơ thu hồi có điều kiện (theo NSX/HSD/quy cách); cần đối chiếu điều kiện trong văn bản nguồn.",
        (*_ATTR, "scope")),
    "VERIFY_PRODUCT_AND_LOCAL_SCOPE": ReasonDisplay(
        "Tên trùng sản phẩm bị thu hồi toàn bộ trong phạm vi văn bản; cần xác nhận đúng sản phẩm và phạm vi áp dụng.",
        ("product_name", "scope")),
    "MULTIPLE_SCOPE_RECORDS": ReasonDisplay("Có nhiều văn bản thu hồi toàn bộ cùng tên; cần đọc từng nguồn.", ("scope",)),
    "ALL_BATCHES_SCOPE_VERIFIED": ReasonDisplay(
        "Sản phẩm thuộc thông báo thu hồi toàn bộ (mọi lô); bạn đã xác nhận tên và cho biết sản phẩm phù hợp với phạm vi."),
    "MISSING_BATCH": ReasonDisplay("Chưa có số lô.", ("batch_number",)),
    "SOURCE_REVIEW_REQUIRED": ReasonDisplay("Trùng hồ sơ đang được rà soát nguồn; chưa đủ căn cứ kết luận."),
    "ATTRIBUTE_CONFLICT": ReasonDisplay(
        "Tên và số lô trùng nhưng NSX/HSD/quy cách/nhà sản xuất không khớp hồ sơ.", (*_ATTR, "manufacturer")),
    "MULTIPLE_EXACT_RECORDS": ReasonDisplay(
        "Nhiều hồ sơ cùng tên và số lô; cần thêm NSX/HSD/quy cách để phân biệt.", _ATTR),
    "VERIFY_NOTICE_SCOPE": ReasonDisplay(
        "Thông tin bạn xác nhận trùng một hồ sơ thu hồi; hãy đọc phạm vi của hồ sơ này và trả lời câu hỏi bên dưới.",
        ("scope",)),
    "SCOPE_NOT_APPLICABLE": ReasonDisplay(
        "Bạn cho biết thông tin trên bao bì không phù hợp với phạm vi của hồ sơ trùng. Chưa đủ căn cứ để kết luận; "
        "hãy kiểm tra lại đơn vị nhập khẩu/chịu trách nhiệm và địa bàn với văn bản nguồn.", ("scope",)),
    "SCOPE_UNDETERMINED": ReasonDisplay(
        "Bạn chưa xác định được sản phẩm có thuộc phạm vi của hồ sơ trùng hay không; cần đọc văn bản nguồn.",
        ("scope",)),
    "VERIFY_OCR_IDENTITY_AND_BATCH": ReasonDisplay(
        "Tên và số lô do OCR đọc trùng hồ sơ; cần bạn xác nhận lại với bao bì.", _ID),
    "EXACT_IDENTITY_BATCH_SCOPE": ReasonDisplay(
        "Tên và số lô trùng hồ sơ thu hồi, và bạn cho biết sản phẩm phù hợp với phạm vi của hồ sơ."),
    "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT": ReasonDisplay(
        "Tên có trong dữ liệu nhưng số lô bạn đã xác nhận không thuộc các lô được công bố trong dữ liệu đã thu thập, "
        "và không có mã lô gần giống của sản phẩm này."),
    "NEAR_CANDIDATES_VERIFY": ReasonDisplay(
        "Có hồ sơ gần giống (tên hoặc số lô lệch nhẹ, kể cả khi bạn đã xác nhận); cần so lại từng ký tự với bao bì.", _ID),
    "VERIFY_OCR_FIELDS": ReasonDisplay("Thông tin do OCR đọc chưa được xác nhận.", _ID),
    "NO_EXACT_RECORD_IN_SNAPSHOT": ReasonDisplay("Không có hồ sơ trùng tên và số lô trong dữ liệu đã thu thập."),
}


# Phạm vi (hợp đồng v0.8, mục 4.8): chỉ hỏi sau khi đã hiện đúng một hồ sơ; câu hỏi ghép từ giá trị có trong hồ sơ.
SCOPE_ASK_REASONS = ("VERIFY_NOTICE_SCOPE", "SCOPE_NOT_APPLICABLE", "SCOPE_UNDETERMINED")
SCOPE_ANSWER_LABELS = {"APPLIES": "Phù hợp", "NOT_APPLICABLE": "Không phù hợp", "UNKNOWN": "Chưa xác định"}


def scope_question(row: dict) -> dict:
    """Câu hỏi phạm vi cho MỘT hồ sơ: chỉ dùng điều kiện có trong hồ sơ, không suy diễn.

    Output: {"conditions": [(nhãn, giá trị)], "question": str}. Hồ sơ không nêu điều kiện nào thì ``question`` rỗng:
    không hỏi câu chung chung "có phù hợp không?" khi không có gì để người dùng so với bao bì (kết quả giữ cần xác minh,
    xem ``services.scope_target``)."""
    conditions = [(label, str(row.get(key) or "").strip()) for label, key in (
        ("Đơn vị chịu trách nhiệm/nhập khẩu", "responsible_company"),
        ("Nhà sản xuất", "manufacturer"),
        ("Địa bàn", "geographic_scope"),
        ("Quy cách", "package_size"),
    ) if str(row.get(key) or "").strip()]
    if conditions:
        question = ("Hồ sơ này áp dụng cho sản phẩm có " + "; ".join(f"{label.lower()}: {value}"
                                                               for label, value in conditions)
                    + ". Thông tin trên bao bì của bạn có phù hợp không?")
    else:
        question = ""
    return {"conditions": conditions, "question": question}


def reason_display(code: str | None) -> ReasonDisplay:
    return REASONS.get(code or "", ReasonDisplay(f"Mã lý do: {code}" if code else "Không có lý do."))


def fields_to_check(reason_code: str | None) -> list[dict[str, str]]:
    return [{"key": k, "label": FIELD_LABELS[k]} for k in reason_display(reason_code).check]


SCOPE_LABELS = {
    "SPECIFIC_BATCH": "Thu hồi theo lô",
    "ALL_BATCHES": "Thu hồi toàn bộ sản phẩm",
    "CONDITIONAL": "Thu hồi có điều kiện",
}


def _safe_url(url: str) -> str:
    url = (url or "").strip()
    return url if url.lower().startswith(("https://", "http://")) else ""


def scope_conditions(row: dict) -> str:
    """Điều kiện áp dụng của hồ sơ để hiện trong bảng evidence. Chỉ ghép giá trị có trong hồ sơ, không suy diễn.

    Hồ sơ CONDITIONAL: NSX, HSD, quy cách và địa bàn; các phạm vi khác: địa bàn nếu có."""
    parts = []
    if row.get("recall_scope") == "CONDITIONAL":
        for label, key in (("NSX", "manufacture_date_norm"), ("HSD", "expiry_date_norm")):
            if row.get(key):
                parts.append(f"{label}: {format_date(row[key])}")
        if row.get("package_size"):
            parts.append(f"Quy cách: {row['package_size']}")
    if row.get("geographic_scope"):
        parts.append(f"Địa bàn: {row['geographic_scope']}")
    return "; ".join(parts)


def evidence_view(row: dict) -> dict:
    """Một hồ sơ (evidence hoặc ứng viên) -> giá trị hiển thị. Ô trống giữ trống, không tự điền."""
    scope = row.get("recall_scope", "")
    similarity = row.get("name_similarity")
    distance = row.get("batch_edit_distance")
    return {
        "record_id": row.get("record_id", ""),
        "product_name": row.get("product_name", ""),
        "batch_number": row.get("batch_number", "") or ("Mọi lô" if scope == "ALL_BATCHES" else ""),
        "package_size": row.get("package_size", ""),
        "manufacture_date": format_date(row.get("manufacture_date_norm", "")),
        "expiry_date": format_date(row.get("expiry_date_norm", "")),
        "manufacturer": row.get("manufacturer", ""),
        "responsible_company": row.get("responsible_company", ""),
        "scope_label": SCOPE_LABELS.get(scope, scope),
        "scope": scope,
        "geographic_scope": row.get("geographic_scope", ""),
        "document_number": row.get("document_number", ""),
        "issuing_authority": row.get("issuing_authority", ""),
        "notice_date": format_date(row.get("notice_date_norm") or row.get("notice_date") or row.get("notice_month", "")),
        "recall_reason": row.get("recall_reason", ""),
        "source_url": _safe_url(row.get("source_url", "")),
        "source_locator": row.get("source_locator", ""),
        "conditions": scope_conditions(row),
        "name_similarity": f"{float(similarity) * 100:.0f}%" if similarity not in (None, "") else "",
        "batch_edit_distance": "" if distance in (None, "") else str(distance),
    }


# --------------------------------------------------------------------------- Hướng dẫn theo trường (A4)

FIELD_HINTS = {
    "product_name": "Chụp thẳng mặt trước, nơi in tên sản phẩm cỡ chữ lớn nhất (kèm thương hiệu, phiên bản như 1/2, A2).",
    "batch_number": "Số lô (LOT/BATCH) thường in ở đáy lon, nắp, mép hộp hoặc mép túi, cạnh NSX/HSD; chụp gần, không lóa.",
    "manufacture_date": "NSX thường in cùng chỗ với số lô và HSD (đáy lon, nắp, mép hộp).",
    "expiry_date": "HSD thường in cạnh số lô; nếu bao bì chỉ ghi 'xem trên nắp/đáy', hãy chụp đúng vị trí đó.",
    "package_size": "Quy cách (khối lượng tịnh, số viên/hộp) thường ở mặt trước, góc dưới.",
    "manufacturer": "Tên nhà sản xuất thường ở mặt sau, gần địa chỉ và số tự công bố.",
}
STATE_HINTS = {
    "REFERENCE_ONLY": "Chỉ đọc được câu chỉ dẫn vị trí in, chưa thấy giá trị thật. Hãy chụp đúng vị trí được chỉ dẫn.",
    "RELATIVE_DURATION": "Bao bì ghi hạn tương đối (vd '24 tháng kể từ NSX'), không phải ngày; nhập ngày in trên bao bì nếu có.",
    "INVALID_DATE": "Ngày đọc được không hợp lệ (vd NSX sau HSD). Kiểm tra lại trên bao bì.",
    "AMBIGUOUS": "Đọc được nhiều giá trị khác nhau. Chọn đúng giá trị in trên bao bì.",
    "REVIEW_UNPARSED": "Có chữ gần nhãn này nhưng chưa chắc là giá trị (nhãn và giá trị có thể nằm ở dòng khác, "
                       "thường gặp khi chữ in dọc). Chọn gợi ý nếu đúng với bao bì, hoặc nhập tay.",
    "SUGGESTED": "Đây chỉ là dòng chữ lớn nhất OCR tìm thấy, chưa chắc là tên sản phẩm.",
}


def field_hint(key: str, state: str) -> str:
    """Một dòng gợi ý cho trường chưa đọc được rõ; trường AVAILABLE không cần gợi ý."""
    if state in ("AVAILABLE", ""):
        return ""
    return STATE_HINTS.get(state) or FIELD_HINTS.get(key, "")


FIELD_SHORT_LABELS = {
    "product_name": "Tên",
    "batch_number": "Số lô",
    "manufacture_date": "NSX",
    "expiry_date": "HSD",
    "package_size": "Quy cách",
    "manufacturer": "Nhà SX",
}


# --------------------------------------------------------------------------- Ứng viên số lô (A2)


def char_diff(a: str, b: str) -> tuple[list[tuple[str, bool]], list[tuple[str, bool]]]:
    """Đánh dấu ký tự khác nhau giữa hai mã: trả (phần của a, phần của b), mỗi phần là
    list (ký tự, khác_nhau). Không chuẩn hóa O/0, I/1: đó chính là chỗ cần người dùng nhìn."""
    from difflib import SequenceMatcher

    left, right = [], []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        left += [(ch, tag != "equal") for ch in a[i1:i2]]
        right += [(ch, tag != "equal") for ch in b[j1:j2]]
    return left, right


def batch_choices(current: str, candidates: list[dict], limit: int = 6) -> list[dict]:
    """Ứng viên có số lô khác mã hiện tại -> lựa chọn hiển thị dạng nút."""
    current = current or ""
    out, seen = [], set()
    for c in candidates:
        value = c.get("batch_number") or ""
        key = (value, c.get("record_id"))
        if not value or value == current or key in seen:
            continue
        seen.add(key)
        mine, theirs = char_diff(current, value)
        out.append({
            "value": value,
            "diff": theirs,
            "current_diff": mine,
            "product_name": c.get("product_name", ""),
            "package_size": c.get("package_size", ""),
            "document_number": c.get("document_number", "") or "không nêu số",
            "record_id": c.get("record_id", ""),
        })
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------- Danh mục thu hồi (B2)

GROUP_LABELS = {
    "clean": ("Theo lô", "ok"),
    "review": ("Cần rà soát", "warn"),
    "supplement": ("Bổ sung", "missing"),
}
REVIEW_NOTE = ("Hồ sơ cần rà soát nguồn (trùng dòng, thiếu hoặc mâu thuẫn ngày…): chỉ để tham khảo, "
               "không dùng làm căn cứ xác nhận sản phẩm thuộc lô thu hồi.")


def group_label(group: str) -> tuple[str, str]:
    return GROUP_LABELS.get(group, (group, "missing"))


def record_row(r: dict) -> dict:
    """Dòng tóm tắt trong danh sách."""
    label, tone = group_label(r.get("group", ""))
    return {
        **evidence_view(r),
        "group": r.get("group", ""),
        "group_label": label,
        "group_tone": tone,
        "is_review": r.get("group") == "review",
    }


def record_detail(r: dict) -> list[tuple[str, str]]:
    """Các trường quan trọng của một hồ sơ, theo thứ tự hiển thị. Ô trống giữ trống."""
    v = evidence_view(r)
    return [
        ("Tên sản phẩm", v["product_name"]),
        ("Nhóm sản phẩm", r.get("product_category", "")),
        ("Thương hiệu", r.get("brand", "")),
        ("Quy cách", v["package_size"]),
        ("Số lô", v["batch_number"]),
        ("Ngày sản xuất", v["manufacture_date"] or r.get("manufacture_date_raw", "")),
        ("Hạn sử dụng", v["expiry_date"] or r.get("expiry_date_raw", "")),
        ("Nhà sản xuất", v["manufacturer"]),
        ("Đơn vị chịu trách nhiệm", v["responsible_company"]),
        ("Số tự công bố", r.get("declaration_number", "")),
        ("Phạm vi thu hồi", v["scope_label"]),
        ("Địa bàn / phạm vi áp dụng", v["geographic_scope"]),
        ("Loại thu hồi", r.get("recall_type", "")),
        ("Lý do thu hồi", v["recall_reason"]),
        ("Số văn bản", v["document_number"]),
        ("Cơ quan", v["issuing_authority"]),
        ("Ngày công bố", v["notice_date"]),
        ("Trạng thái tại snapshot", r.get("status_as_of_snapshot", "")),
        ("Ghi chú xác minh", r.get("verification_note", "")),
        ("Quality flag", r.get("quality_flag", "")),
        ("Lý do cần rà soát", r.get("preprocessing_review_reason", "")),
        ("Mã hồ sơ", v["record_id"]),
    ]
