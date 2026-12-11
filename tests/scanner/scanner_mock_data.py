"""Hằng số và hàm dùng chung cho test scanner (dữ liệu mô phỏng của src/modeling/app_api_mock.py)."""

import io

from PIL import Image

# Dữ liệu mô phỏng của engine mock (src/modeling/app_api_mock.py)
A_NAME, A_LOT, A_ID = "SẢN PHẨM MẪU A", "0725", "VN-B-MAU-001"
B_NAME, B_LOT = "BÁNH QUY MẪU B", "0001"
REVIEW_NAME, REVIEW_LOT, REVIEW_ID = "SỮA BỘT MẪU C", "0042", "VN-B-MAU-901"
ALL_BATCHES_NAME, ALL_BATCHES_ID = "NƯỚC TƯƠNG MẪU D", "VN-S-MAU-001"
CONDITIONAL_NAME = "KẸO DẺO MẪU E"


def image_bytes(fmt="PNG", size=(40, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 200, 200)).save(buf, fmt)
    return buf.getvalue()


def stored_review(client, review_id) -> dict:
    """Trạng thái review trong session (JSON) của ``client``."""
    return client.session["scanner_reviews"][review_id]


# --------------------------------------------------------------------------- Hợp đồng v0.8 (mục 4.8)
# Xác nhận tên + mã lô là MỘT nút bấm (name="action"); phạm vi trả lời ở trang kết quả cho đúng một hồ sơ.
CONFIRM = {"action": "confirm"}
UNCONFIRMED = {"action": "unconfirmed"}
SCOPE_ASK_REASONS = ("VERIFY_NOTICE_SCOPE", "SCOPE_NOT_APPLICABLE", "SCOPE_UNDETERMINED")


def review_id_of(resp) -> str:
    import re
    return re.search(r"/scan/(?:review|result)/([0-9a-f]{32})/", resp["Location"]).group(1)


def answer_scope(client, review_id, answer="APPLIES"):
    """Trả lời câu hỏi phạm vi đang hiện (như người dùng bấm nút) nếu kết quả đang hỏi; trả response POST hoặc None."""
    from django.urls import reverse
    state = stored_review(client, review_id)
    if state["decision"]["reason"] not in SCOPE_ASK_REASONS or len(state["evidence"]) != 1:
        return None
    return client.post(reverse("scanner:scope", args=[review_id]), {
        "record_id": state["evidence"][0]["record_id"], "dataset_version": state["data_version"], "answer": answer})


def submit(client, url, data, scope=None):
    """POST form xác minh/tra cứu; nếu ``scope`` và kết quả hỏi phạm vi thì trả lời luôn. Trả response cuối (302)."""
    resp = client.post(url, data)
    if scope is None or resp.status_code != 302:
        return resp
    answered = answer_scope(client, review_id_of(resp), scope)
    return answered if answered is not None else resp


def assert_not_preconfirmed(html: str) -> None:
    """Giao diện 11/12: đúng MỘT ô tick «Xác nhận thông tin» (name="action" value="confirm"), không bao giờ tick sẵn;
    ô ẩn đi kèm luôn là action=unconfirmed và đứng trước ô tick (tick thì giá trị sau cùng "confirm" được dùng)."""
    import re
    boxes = re.findall(r'<input[^>]*type="checkbox"[^>]*>', html)
    assert len(boxes) == 1 and 'name="action" value="confirm"' in boxes[0] and "checked" not in boxes[0], boxes
    hidden = re.findall(r'<input type="hidden" name="action"[^>]*>', html)
    assert hidden == ['<input type="hidden" name="action" value="unconfirmed">'], hidden
    assert html.index(hidden[0]) < html.index(boxes[0])
