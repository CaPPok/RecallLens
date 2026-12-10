"""Trang review: ảnh xem trước + khung OCR, chọn mã lô gần giống, chụp thêm ảnh, gợi ý theo trường."""

import io
import json
import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from PIL import Image
from scanner_mock_data import A_LOT, A_NAME, stored_review

from scanner import services

POLY_NAME = [[10, 10], [300, 10], [300, 40], [10, 40]]
POLY_LOT = [[10, 60], [200, 60], [200, 90], [10, 90]]
POLY_HSD = [[10, 100], [200, 100], [200, 130], [10, 130]]


def upload_file(size=(400, 300), fmt="PNG", exif_orientation=None, name="a.png"):
    buf = io.BytesIO()
    im = Image.new("RGB", size, (230, 230, 230))
    if exif_orientation:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation
        im.save(buf, "JPEG", exif=exif)
        fmt, name = "JPEG", "a.jpg"
    else:
        im.save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=f"image/{fmt.lower()}")


def start(client, files=None) -> str:
    resp = client.post(reverse("scanner:upload"), {"images": files or [upload_file()]})
    assert resp.status_code == 302, resp.content.decode()[:500]
    return re.search(r"/scan/(?:review|result)/([0-9a-f]{32})/", resp["Location"]).group(1)


def verify_html(client, review_id) -> str:
    resp = client.get(reverse("scanner:verify", args=[review_id]))
    assert resp.status_code == 200
    return resp.content.decode()


# --------------------------------------------------------------------------- Ảnh xem trước + quyền


def test_preview_is_small_jpeg_no_store_and_exif_rotated(client):
    rid = start(client, [upload_file((2000, 1000)), upload_file((200, 100), exif_orientation=6)])
    for index, expected in ((0, (1280, 640)), (1, (100, 200))):
        resp = client.get(reverse("scanner:preview", args=[rid, index]))
        assert resp.status_code == 200 and resp["Content-Type"] == "image/jpeg"
        assert "no-store" in resp["Cache-Control"]
        assert Image.open(io.BytesIO(b"".join(resp.streaming_content))).size == expected
    assert stored_review(client, rid)["images"][1]["ocr_size"] == [100, 200]  # hệ tọa độ polygon = ảnh đã xoay


def test_review_pages_and_preview_are_private_to_session(client):
    rid = start(client)
    other = Client()
    assert other.get(reverse("scanner:preview", args=[rid, 0])).status_code == 404
    assert other.get(reverse("scanner:verify", args=[rid])).status_code == 404
    assert other.get(reverse("scanner:result", args=[rid])).status_code == 404
    assert other.get(reverse("scanner:add_images", args=[rid])).status_code == 404


def test_preview_missing_index_or_deleted_file_is_404(client, settings):
    rid = start(client)
    assert client.get(reverse("scanner:preview", args=[rid, 1])).status_code == 404
    for f in (settings.RECALLLENS_TMP_DIR / rid).glob("preview_*.jpg"):
        f.unlink()
    assert client.get(reverse("scanner:preview", args=[rid, 0])).status_code == 404


def test_overlay_polygons_roles_and_fill_values(client, fake_engine):
    fake_engine.lines = [
        {"text": f"Tên sản phẩm: {A_NAME}", "confidence": .9, "polygon": POLY_NAME},
        {"text": f"LOT: {A_LOT}", "confidence": .9, "polygon": POLY_LOT},
        {"text": "HSD: 09/06/2027", "confidence": .9, "polygon": POLY_HSD},
    ]
    rid = start(client)
    html = verify_html(client, rid)
    assert 'viewBox="0 0 400 300"' in html
    assert re.search(r'<polygon class="rl-box rl-box--batch_number" points="10\.0,60\.0 200\.0,60\.0', html)
    assert 'class="rl-box rl-box--product_name"' in html and 'class="rl-box rl-box--expiry_date"' in html
    fills = json.loads(re.search(r'<script id="rl-line-fill" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert fills["1"]["batch_number"] == A_LOT
    assert fills["2"]["expiry_date"] == "2027-06-09"
    assert fills["0"]["product_name"] == A_NAME
    assert "data-toggle-boxes" in html
    # Ô xác nhận vẫn không tick sẵn
    for name in ("confirm_product_name", "confirm_batch_number", "confirm_scope"):
        assert "checked" not in re.search(rf'<input[^>]*name="{name}"[^>]*>', html).group(0)


@pytest.mark.parametrize("text,iso", [("15/07/2025", "2025-07-15"), ("15-07-25", "2025-07-15"), ("2025-07-15", "2025-07-15"),
                                      ("31/02/2025", ""), ("xem trên đáy lon", ""), ("07/2025", "")])
def test_line_fill_date_parsing_never_guesses(text, iso):
    assert services._iso_date(text) == iso


# --------------------------------------------------------------------------- Chọn mã lô gần giống


def test_near_batch_choices_are_buttons_that_do_not_confirm(client):
    resp = client.post(reverse("scanner:manual"), {
        "product_name": A_NAME, "batch_number": "O725",
        "confirm_product_name": "on", "confirm_batch_number": "on"})
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    result = client.get(resp["Location"]).content.decode()
    assert 'data-status="UNCERTAIN"' in result and "#rl-batch-choice" in result

    html = verify_html(client, rid)
    section = re.search(r'<section class="rl-card rl-choice".*?</section>', html, re.S).group(0)
    assert "Mã lô trên hộp là" in section and "<mark>O</mark>725" in section
    buttons = re.findall(r"<button[^>]*>", section)
    assert buttons and all('type="button"' in b for b in buttons)  # không tự gửi form
    assert 'data-fill-value="0725"' in section and 'data-confirm-target="id_confirm_batch_number"' in section
    assert "<mark>0</mark>725" in section
    assert "nhập tay" in section
    assert "checked" not in re.search(r'<input[^>]*name="confirm_batch_number"[^>]*>', html).group(0)


# --------------------------------------------------------------------------- Chụp thêm ảnh


def test_add_images_reocrs_all_images_keeps_user_values_and_resets_confirmations(client, fake_engine):
    fake_engine.lines = [{"text": "SẢN PHẨM MẪU A", "confidence": .9, "polygon": POLY_NAME}]
    rid = start(client)
    assert fake_engine.image_counts == [1]
    client.post(reverse("scanner:verify", args=[rid]), {
        "product_name": A_NAME, "confirm_product_name": "on", "package_size": "500 g"})
    state = stored_review(client, rid)
    assert state["corrections"]["product_name"] == A_NAME and state["decision"] is not None
    assert state["confirmations"]["identity_verified"] is True

    fake_engine.pages = [[{"text": "SẢN PHẨM MẪU A", "confidence": .9, "polygon": POLY_NAME}],
                         [{"text": f"LOT: {A_LOT}", "confidence": .9, "polygon": POLY_LOT}]]
    resp = client.post(reverse("scanner:add_images", args=[rid]), {"images": [upload_file()]})
    assert resp.status_code == 302 and "/scan/review/" in resp["Location"]
    # Hợp đồng chỉ có extract_images(images): trích xuất lại trên mọi ảnh của review
    assert fake_engine.image_counts == [1, 2]

    state = stored_review(client, rid)
    assert len(state["images"]) == 2 and [line["image_index"] for line in state["ocr_lines"]] == [0, 1]
    assert state["fields"]["batch_number"]["value"] == A_LOT  # trích xuất lại trên toàn bộ dòng
    assert state["corrections"] == {"product_name": A_NAME, "package_size": "500 g"}  # giữ giá trị người dùng sửa
    assert state["decision"] is None and state["confirmations"] == {}  # văn bản OCR đã đổi: phải xác nhận lại

    html = verify_html(client, rid)
    assert f'value="{A_NAME}"' in html  # giá trị đã sửa vẫn hiện
    assert reverse("scanner:preview", args=[rid, 1]) in html
    assert "checked" not in re.search(r'<input[^>]*name="confirm_product_name"[^>]*>', html).group(0)
    assert client.get(reverse("scanner:result", args=[rid])).status_code == 302  # chưa có kết quả cho đến khi xác nhận lại


def test_add_images_respects_total_limit(client, fake_engine):
    rid = start(client, [upload_file(), upload_file()])
    resp = client.post(reverse("scanner:add_images", args=[rid]), {"images": [upload_file() for _ in range(3)]})
    assert resp.status_code == 400 and "chỉ còn được thêm 2 ảnh" in resp.content.decode()
    assert fake_engine.calls == 1
    client.post(reverse("scanner:add_images", args=[rid]), {"images": [upload_file(), upload_file()]})
    page = client.get(reverse("scanner:add_images", args=[rid])).content.decode()
    assert "đã có đủ 4 ảnh" in page


def test_add_images_failure_keeps_review_and_removes_new_files(client, fake_engine, settings):
    from src.modeling.app_contract import EngineError

    rid = start(client)
    fake_engine.raises = EngineError("OCR_FAILED", "lỗi")
    resp = client.post(reverse("scanner:add_images", args=[rid]), {"images": [upload_file()]})
    assert resp.status_code == 500 and 'data-status="ERROR"' in resp.content.decode()
    assert len(stored_review(client, rid)["images"]) == 1
    assert sorted(p.name for p in (settings.RECALLLENS_TMP_DIR / rid).iterdir()) == ["img_0.png", "preview_0.jpg"]


def test_manual_review_cannot_add_images_and_shows_no_ocr_hints(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "confirm_product_name": "on"})
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    assert client.get(reverse("scanner:add_images", args=[rid])).status_code == 404
    html = verify_html(client, rid)
    assert "data-hint" not in html and "Không thấy" not in html  # không có OCR thì không hiện trạng thái/gợi ý OCR
    assert "Bổ sung ảnh" not in html


# --------------------------------------------------------------------------- Gợi ý + thời gian


def test_field_hints_and_ocr_seconds(client, fake_engine):
    fake_engine.lines = [{"text": f"Tên sản phẩm: {A_NAME}", "confidence": .9, "polygon": POLY_NAME},
                         {"text": "HSD: xem trên đáy lon", "confidence": .9, "polygon": POLY_HSD}]
    rid = start(client)
    html = verify_html(client, rid)
    batch = re.search(r'data-field="batch_number".*?</div>\s*</div>', html, re.S).group(0)
    assert "thường in ở đáy lon" in batch
    expiry = re.search(r'data-field="expiry_date".*?data-field="package_size"', html, re.S).group(0)
    assert "Chỉ đọc được câu chỉ dẫn vị trí in" in expiry
    name = re.search(r'data-field="product_name".*?data-field="batch_number"', html, re.S).group(0)
    assert "data-hint" not in name  # trường đọc được thì không cần gợi ý
    assert "data-ocr-seconds" not in html  # bản demo: không hiện thời gian OCR


def test_label_alone_shows_next_line_candidates_as_suggestions_not_filled(client, fake_engine):
    """KI-10 (chữ in dọc): nhãn "NSX"/"HSD" đứng riêng, giá trị ở dòng sau. Engine để trống (REVIEW_UNPARSED, hợp đồng
    v0.4 mục 3.2): trang review hiện ứng viên thành nút gợi ý, không tô dòng như đã điền, ô ngày vẫn trống."""
    fake_engine.lines = [
        {"text": f"Tên sản phẩm: {A_NAME}", "confidence": .9, "polygon": POLY_NAME},
        {"text": "HSD", "confidence": .9, "polygon": POLY_LOT},
        {"text": "27 06 27", "confidence": .9, "polygon": POLY_HSD},
    ]
    rid = start(client)
    html = verify_html(client, rid)
    expiry = re.search(r'data-field="expiry_date".*?data-field="package_size"', html, re.S).group(0)
    assert "Thấy nhãn, chưa đọc được giá trị" in expiry
    assert "dòng bên cạnh" in expiry
    assert 'data-fill-value="2027-06-27"' in expiry
    assert not re.search(r'value="[^"]+"', re.search(r'<input[^>]*name="expiry_date"[^>]*>', expiry).group(0))
    assert 'class="rl-box rl-box--expiry_date"' not in html  # dòng "27 06 27" không được tô như đã là HSD
    fills = json.loads(re.search(r'<script id="rl-line-fill" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert fills["2"]["expiry_date"] == "2027-06-27"  # người dùng tự chạm dòng thì vẫn điền được
