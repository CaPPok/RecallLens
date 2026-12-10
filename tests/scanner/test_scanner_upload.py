"""T4.02: upload (camera/thư viện), kiểm tra phía server, ảnh tạm theo TTL, lỗi kỹ thuật không thành kết quả."""

import io
import os
import re
import time

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from scanner import engine_client, services
from src.modeling.app_contract import EngineError

from scanner_mock_data import A_LOT, A_NAME, stored_review

UPLOAD = reverse("scanner:upload")


def png(name="a.png", fmt="PNG", content_type="image/png"):
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (220, 220, 220)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=content_type)


def review_id_of(resp) -> str:
    return re.search(r"/scan/review/([0-9a-f]{32})/", resp["Location"]).group(1)


def test_upload_page_has_camera_and_library_inputs(client):
    html = client.get(UPLOAD).content.decode()
    assert 'capture="environment"' in html
    assert html.count('accept="image/*"') == 2
    assert 'enctype="multipart/form-data"' in html
    assert "csrfmiddlewaretoken" in html


@pytest.mark.parametrize("fmt,ctype", [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp")])
def test_valid_upload_runs_ocr_once_and_redirects_to_review(client, fake_engine, fmt, ctype):
    resp = client.post(UPLOAD, {"images": [png(f"a.{fmt.lower()}", fmt, ctype), png("b.png")]})
    assert resp.status_code == 302 and "/scan/review/" in resp["Location"]
    assert fake_engine.image_counts == [2]  # một lần extract_images cho cả hai ảnh

    page = client.get(resp["Location"])
    html = page.content.decode()
    assert page.status_code == 200
    assert A_NAME in html and A_LOT in html
    assert "Xem văn bản OCR gốc" in html


def test_review_state_lives_in_session_and_temp_images_in_tmp_dir(client, settings):
    resp = client.post(UPLOAD, {"images": [png("a.png"), png("b.png")]})
    rid = review_id_of(resp)
    state = stored_review(client, rid)
    assert state["origin"] == "ocr" and len(state["images"]) == 2
    assert all(k in state for k in ("fields", "ocr_lines", "corrections", "confirmations"))
    assert not any(isinstance(v, (bytes, bytearray)) for v in state.values())  # không giữ ảnh trong session
    folder = settings.RECALLLENS_TMP_DIR / rid
    assert sorted(p.name for p in folder.iterdir()) == ["img_0.png", "img_1.png", "preview_0.jpg", "preview_1.jpg"]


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


def test_file_over_limit_is_rejected(client, fake_engine):
    big = SimpleUploadedFile("big.jpg", b"\xff" * (services.max_image_bytes() + 1), content_type="image/jpeg")
    resp = client.post(UPLOAD, {"images": [big]})
    assert resp.status_code == 400
    assert "lớn hơn 10 MB" in resp.content.decode()
    assert fake_engine.calls == 0


def test_limits_come_from_settings(client, fake_engine, settings):
    settings.RECALLLENS_MAX_IMAGES = 2
    settings.RECALLLENS_MAX_IMAGE_MB = 1
    resp = client.post(UPLOAD, {"images": [png(f"{i}.png") for i in range(3)]})
    assert resp.status_code == 400 and "tối đa 2 ảnh" in resp.content.decode()
    big = SimpleUploadedFile("big.jpg", b"\xff" * (1024 * 1024 + 1), content_type="image/jpeg")
    resp = client.post(UPLOAD, {"images": [big]})
    assert resp.status_code == 400 and "lớn hơn 1 MB" in resp.content.decode()
    assert fake_engine.calls == 0
    html = client.get(UPLOAD).content.decode()
    assert 'data-max-files="2"' in html and f'data-max-bytes="{1024 * 1024}"' in html


def test_more_than_4_images_is_rejected(client, fake_engine):
    resp = client.post(UPLOAD, {"images": [png(f"{i}.png") for i in range(5)]})
    assert resp.status_code == 400
    assert "tối đa 4 ảnh" in resp.content.decode()
    assert fake_engine.calls == 0


def test_rejected_upload_leaves_no_temp_files(client, settings):
    client.post(UPLOAD, {"images": [png(f"{i}.png") for i in range(5)]})
    assert not settings.RECALLLENS_TMP_DIR.exists() or not any(settings.RECALLLENS_TMP_DIR.iterdir())


@pytest.mark.parametrize("code,status", [("ARTIFACTS_MISSING", 503), ("OCR_FAILED", 500), ("INVALID_IMAGE", 400)])
def test_engine_errors_show_error_page_not_a_decision(client, fake_engine, settings, code, status):
    fake_engine.raises = EngineError(code, "chi tiết kỹ thuật")
    resp = client.post(UPLOAD, {"images": [png()]})
    html = resp.content.decode()
    assert resp.status_code == status
    assert 'data-status="ERROR"' in html
    for label in ("MATCHED", "NOT_MATCHED", "UNCERTAIN", "Khớp hồ sơ thu hồi", "Chưa thấy trong dữ liệu đã thu thập", "Cần xác minh"):
        assert label not in html
    assert "chi tiết kỹ thuật" not in html  # chi tiết kỹ thuật không lộ ra người dùng
    assert not any(settings.RECALLLENS_TMP_DIR.iterdir())  # ảnh tạm bị xóa khi lỗi


def test_missing_real_engine_module_is_artifacts_missing(client, settings, monkeypatch):
    settings.RECALLLENS_ENGINE = "real"
    real_import = engine_client.importlib.import_module

    def fake_import(name, *a, **k):
        if name == engine_client.REAL_MODULE:
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
        return real_import(name, *a, **k)

    monkeypatch.setattr(engine_client.importlib, "import_module", fake_import)
    resp = client.post(UPLOAD, {"images": [png()]})
    assert resp.status_code == 503 and 'data-status="ERROR"' in resp.content.decode()


def test_temp_images_removed_after_ttl_and_review_expires(client, settings):
    rid = review_id_of(client.post(UPLOAD, {"images": [png()]}))
    folder = settings.RECALLLENS_TMP_DIR / rid
    assert folder.is_dir()
    assert client.get(reverse("scanner:verify", args=[rid])).status_code == 200

    settings.RECALLLENS_UPLOAD_TTL_MIN = 0  # hết hạn ngay
    time.sleep(0.01)
    assert client.get(reverse("scanner:verify", args=[rid])).status_code == 404
    assert not folder.exists()
    assert rid not in client.session.get("scanner_reviews", {})


def test_abandoned_temp_dirs_are_purged_on_next_upload(client, settings):
    stale = settings.RECALLLENS_TMP_DIR / ("a" * 32)
    stale.mkdir(parents=True)
    (stale / "img_0.png").write_bytes(b"x")
    old = time.time() - 3600
    os.utime(stale, (old, old))
    fresh = settings.RECALLLENS_TMP_DIR / ("b" * 32)
    fresh.mkdir()
    client.post(UPLOAD, {"images": [png()]})
    assert not stale.exists() and fresh.exists()


def test_session_keeps_only_a_few_reviews_and_deletes_old_images(client, settings):
    ids = [review_id_of(client.post(UPLOAD, {"images": [png()]})) for _ in range(services.SESSION_LIMIT + 2)]
    kept = set(client.session["scanner_reviews"])
    assert kept == set(ids[-services.SESSION_LIMIT:])
    assert all((settings.RECALLLENS_TMP_DIR / i).is_dir() == (i in kept) for i in ids)
