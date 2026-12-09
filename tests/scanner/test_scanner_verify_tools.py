"""A1–A4: ảnh xem trước + khung OCR, chọn mã lô gần giống, chụp thêm ảnh, gợi ý theo trường."""

import io
import json
import re

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from PIL import Image

from scanner import services

NAN_NAME = "Nestlé NAN OPTIPRO PLUS 2 800g"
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


def verify_html(client, scan_id) -> str:
    resp = client.get(reverse("scanner:verify", args=[scan_id]))
    assert resp.status_code == 200
    return resp.content.decode()


# --------------------------------------------------------------------------- A1: xem trước + quyền


def test_preview_is_small_jpeg_no_store_and_exif_rotated(client):
    scan_id = start(client, [upload_file((2000, 1000)), upload_file((200, 100), exif_orientation=6)])
    for index, expected in ((0, (1280, 640)), (1, (100, 200))):
        resp = client.get(reverse("scanner:preview", args=[scan_id, index]))
        assert resp.status_code == 200 and resp["Content-Type"] == "image/jpeg"
        assert "no-store" in resp["Cache-Control"]
        assert Image.open(io.BytesIO(resp.content)).size == expected
    scan = services.get_scan(scan_id)
    assert scan.images[1].ocr_size == (100, 200)  # hệ tọa độ polygon = ảnh đã xoay


def test_preview_and_scan_pages_are_private_to_session(client):
    scan_id = start(client)
    other = Client()
    assert other.get(reverse("scanner:preview", args=[scan_id, 0])).status_code == 404
    assert other.get(reverse("scanner:verify", args=[scan_id])).status_code == 404
    assert other.get(reverse("scanner:result", args=[scan_id])).status_code == 404
    assert other.get(reverse("scanner:add_images", args=[scan_id])).status_code == 404


def test_preview_expired_or_missing_index_is_404(client):
    scan_id = start(client)
    assert client.get(reverse("scanner:preview", args=[scan_id, 1])).status_code == 404
    cache.clear()  # hết TTL
    assert client.get(reverse("scanner:preview", args=[scan_id, 0])).status_code == 404
    assert client.get(reverse("scanner:verify", args=[scan_id])).status_code == 404


def test_overlay_polygons_roles_and_fill_values(client, fake_engine):
    fake_engine.lines = [
        {"text": f"Tên sản phẩm: {NAN_NAME}", "confidence": .9, "polygon": POLY_NAME},
        {"text": "LOT: 51700017C2", "confidence": .9, "polygon": POLY_LOT},
        {"text": "HSD: 09/06/2027", "confidence": .9, "polygon": POLY_HSD},
    ]
    scan_id = start(client)
    html = verify_html(client, scan_id)
    assert 'viewBox="0 0 400 300"' in html
    assert re.search(r'<polygon class="rl-box rl-box--batch_number" points="10\.0,60\.0 200\.0,60\.0', html)
    assert 'class="rl-box rl-box--product_name"' in html and 'class="rl-box rl-box--expiry_date"' in html
    fills = json.loads(re.search(r'<script id="rl-line-fill" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert fills["1"]["batch_number"] == "51700017C2"
    assert fills["2"]["expiry_date"] == "2027-06-09"
    assert fills["0"]["product_name"] == NAN_NAME
    assert "data-toggle-boxes" in html
    # Ô xác nhận vẫn không tick sẵn
    for name in ("confirm_product_name", "confirm_batch_number", "confirm_scope"):
        assert "checked" not in re.search(rf'<input[^>]*name="{name}"[^>]*>', html).group(0)


# --------------------------------------------------------------------------- A2: chọn mã lô gần giống


def test_near_batch_choices_are_buttons_that_do_not_confirm(client):
    resp = client.post(reverse("scanner:manual"), {
        "product_name": NAN_NAME, "batch_number": "51700017C9",
        "confirm_product_name": "on", "confirm_batch_number": "on"})
    scan_id = re.search(r"/scan/(?:review|result)/([0-9a-f]{32})/", resp["Location"]).group(1)
    result = client.get(resp["Location"]).content.decode()
    assert 'data-status="UNCERTAIN"' in result and "#rl-batch-choice" in result

    html = verify_html(client, scan_id)
    section = re.search(r'<section class="rl-card rl-choice".*?</section>', html, re.S).group(0)
    assert "Mã lô trên hộp là" in section and "51700017C<mark>9</mark>" in section
    buttons = re.findall(r"<button[^>]*>", section)
    assert buttons and all('type="button"' in b for b in buttons)  # không tự gửi form
    assert 'data-fill-value="51700017C2"' in section and 'data-confirm-target="id_confirm_batch_number"' in section
    assert "51700017C<mark>2</mark>" in section
    assert "nhập tay" in section
    assert "checked" not in re.search(r'<input[^>]*name="confirm_batch_number"[^>]*>', html).group(0)


# --------------------------------------------------------------------------- A3: chụp thêm ảnh


def test_add_images_runs_ocr_only_for_new_image_and_keeps_user_values(client, fake_engine):
    fake_engine.lines = [{"text": "NAN OPTIPRO PLUS", "confidence": .9, "polygon": POLY_NAME}]
    scan_id = start(client)
    assert fake_engine.calls == 1
    client.post(reverse("scanner:verify", args=[scan_id]), {
        "product_name": NAN_NAME, "confirm_product_name": "on", "package_size": "800g"})
    assert services.get_scan(scan_id).corrections["product_name"] == NAN_NAME

    fake_engine.lines = [{"text": "LOT: 51700017C2", "confidence": .9, "polygon": POLY_LOT}]
    resp = client.post(reverse("scanner:add_images", args=[scan_id]), {"images": [upload_file()]})
    assert resp.status_code == 302 and "/scan/review/" in resp["Location"]
    assert fake_engine.calls == 2  # chỉ OCR ảnh mới

    scan = services.get_scan(scan_id)
    assert scan.image_count == 2 and [line["image_index"] for line in scan.ocr_lines] == [0, 1]
    assert scan.fields["batch_number"]["value"] == "51700017C2"  # trích xuất lại trên toàn bộ dòng
    assert scan.corrections == {"product_name": NAN_NAME, "package_size": "800g"}
    assert scan.query["product_name"] == NAN_NAME and scan.query["batch_number"] == "51700017C2"

    html = verify_html(client, scan_id)
    assert f'value="{NAN_NAME}"' in html  # giá trị đã sửa vẫn hiện
    assert reverse("scanner:preview", args=[scan_id, 1]) in html


def test_add_images_respects_total_limit(client, fake_engine):
    scan_id = start(client, [upload_file(), upload_file()])
    resp = client.post(reverse("scanner:add_images", args=[scan_id]), {"images": [upload_file() for _ in range(3)]})
    assert resp.status_code == 400 and "chỉ còn được thêm 2 ảnh" in resp.content.decode()
    assert fake_engine.calls == 2
    client.post(reverse("scanner:add_images", args=[scan_id]), {"images": [upload_file(), upload_file()]})
    page = client.get(reverse("scanner:add_images", args=[scan_id])).content.decode()
    assert "đã có đủ 4 ảnh" in page


def test_manual_scan_cannot_add_images(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": NAN_NAME, "confirm_product_name": "on"})
    scan_id = re.search(r"/scan/(?:review|result)/([0-9a-f]{32})/", resp["Location"]).group(1)
    assert client.get(reverse("scanner:add_images", args=[scan_id])).status_code == 404
    html = verify_html(client, scan_id)
    assert "data-hint" not in html and "Không thấy" not in html  # không có OCR thì không hiện trạng thái/gợi ý OCR
    assert "Chụp thêm mặt có số lô" not in html


# --------------------------------------------------------------------------- A4: gợi ý + thời gian


def test_field_hints_and_ocr_seconds(client, fake_engine):
    fake_engine.lines = [{"text": f"Tên sản phẩm: {NAN_NAME}", "confidence": .9, "polygon": POLY_NAME},
                         {"text": "HSD: xem trên đáy lon", "confidence": .9, "polygon": POLY_HSD}]
    scan_id = start(client)
    html = verify_html(client, scan_id)
    batch = re.search(r'data-field="batch_number".*?</div>\s*</div>', html, re.S).group(0)
    assert "thường in ở đáy lon" in batch
    expiry = re.search(r'data-field="expiry_date".*?data-field="package_size"', html, re.S).group(0)
    assert "Chỉ đọc được câu chỉ dẫn vị trí in" in expiry
    name = re.search(r'data-field="product_name".*?data-field="batch_number"', html, re.S).group(0)
    assert "data-hint" not in name  # trường đọc được thì không cần gợi ý
    assert re.search(r"data-ocr-seconds>[\d,.]+ giây", html)
