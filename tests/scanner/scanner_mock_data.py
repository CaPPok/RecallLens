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
