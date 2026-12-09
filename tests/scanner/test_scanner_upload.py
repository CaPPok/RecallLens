"""Upload: kiểm tra ở server (số lượng, kích thước, loại file) và luồng OCR -> trang xác minh."""

import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from scanner import forms, services

UPLOAD = reverse("scanner:upload")


def png(name="a.png", fmt="PNG", content_type="image/png"):
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (220, 220, 220)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=content_type)


def test_upload_page_has_camera_and_library_inputs(client):
    html = client.get(UPLOAD).content.decode()
    assert 'capture="environment"' in html
    assert html.count('accept="image/*"') == 2
    assert 'enctype="multipart/form-data"' in html


@pytest.mark.parametrize("fmt,ctype", [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp")])
def test_valid_upload_runs_ocr_and_redirects_to_verify(client, fake_engine, fmt, ctype):
    resp = client.post(UPLOAD, {"images": [png(f"a.{fmt.lower()}", fmt, ctype), png("b.png")]})
    assert resp.status_code == 302 and "/scan/review/" in resp["Location"]
    assert fake_engine.calls == 2  # 1 lần OCR cho mỗi ảnh

    page = client.get(resp["Location"])
    html = page.content.decode()
    assert page.status_code == 200
    assert "Nestlé NAN OPTIPRO PLUS 2 800g" in html and "51700017C2" in html
    assert "Xem văn bản OCR gốc" in html


def test_no_file_is_rejected(client, fake_engine):
    resp = client.post(UPLOAD, {})
    assert resp.status_code == 400
    assert "ít nhất 1 ảnh" in resp.content.decode()
    assert fake_engine.calls == 0


def test_wrong_file_type_is_rejected_even_with_image_extension(client, fake_engine):
    fake = SimpleUploadedFile("anh.jpg", b"%PDF-1.7 not an image", content_type="image/jpeg")
    resp = client.post(UPLOAD, {"images": [fake]})
    assert resp.status_code == 400
    assert "không phải ảnh" in resp.content.decode()
    assert fake_engine.calls == 0


def test_disallowed_image_format_is_rejected(client, fake_engine):
    resp = client.post(UPLOAD, {"images": [png("a.gif", "GIF", "image/gif")]})
    assert resp.status_code == 400
    assert fake_engine.calls == 0


def test_file_over_10mb_is_rejected(client, fake_engine):
    big = SimpleUploadedFile("big.jpg", b"\xff" * (forms.MAX_FILE_BYTES + 1), content_type="image/jpeg")
    resp = client.post(UPLOAD, {"images": [big]})
    assert resp.status_code == 400
    assert "lớn hơn 10 MB" in resp.content.decode()
    assert fake_engine.calls == 0


def test_more_than_4_images_is_rejected(client, fake_engine):
    resp = client.post(UPLOAD, {"images": [png(f"{i}.png") for i in range(5)]})
    assert resp.status_code == 400
    assert "tối đa 4 ảnh" in resp.content.decode()
    assert fake_engine.calls == 0


def test_ocr_engine_unavailable_shows_error_not_not_matched(client, monkeypatch):
    def boom():
        raise RuntimeError("Install OCR dependencies")

    monkeypatch.setattr(services, "_create_engine", boom)
    resp = client.post(UPLOAD, {"images": [png()]})
    html = resp.content.decode()
    assert resp.status_code == 503
    assert 'data-status="ERROR"' in html
    assert "NOT_MATCHED" not in html and "Chưa tìm thấy" not in html


def test_ocr_failure_during_inference_is_error(client, fake_engine, monkeypatch):
    def fail(arr):
        raise ValueError("RapidOCR returned inconsistent text/score/box lengths.")

    monkeypatch.setattr(fake_engine, "recognize", fail)
    resp = client.post(UPLOAD, {"images": [png()]})
    assert resp.status_code == 500
    assert 'data-status="ERROR"' in resp.content.decode()
