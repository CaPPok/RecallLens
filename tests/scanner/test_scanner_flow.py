"""Luồng xác minh -> kết quả: không OCR lại, ô xác nhận mặc định không tick, disclaimer luôn có."""

import io
import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from scanner import presentation as P
from scanner import services

NAN_NAME = "Nestlé NAN OPTIPRO PLUS 2 800g"
NAN_LOT = "51700017C2"
DISCLAIMER_START = "Đối chiếu với dữ liệu thu hồi đã thu thập đến 06/12/2026."


def png():
    buf = io.BytesIO()
    Image.new("RGB", (40, 30)).save(buf, "PNG")
    return SimpleUploadedFile("a.png", buf.getvalue(), content_type="image/png")


def start_scan(client) -> str:
    resp = client.post(reverse("scanner:upload"), {"images": [png()]})
    assert resp.status_code == 302
    return re.search(r"/scan/(?:review|result)/([0-9a-f]{32})/", resp["Location"]).group(1)


def status_of(html: str) -> str:
    return re.search(r'class="rl-status [^"]*" data-status="(\w+)"', html).group(1)


def checkbox_is_checked(html: str, name: str) -> bool:
    tag = re.search(rf'<input[^>]*name="{name}"[^>]*>', html).group(0)
    return "checked" in tag


VERIFY_ALL = {"product_name": NAN_NAME, "batch_number": NAN_LOT, "confirm_product_name": "on",
              "confirm_batch_number": "on", "confirm_scope": "on"}


def test_confirm_checkboxes_default_unchecked_on_verify_and_manual(client):
    scan_id = start_scan(client)
    for url in (reverse("scanner:verify", args=[scan_id]), reverse("scanner:manual")):
        html = client.get(url).content.decode()
        for name in ("confirm_product_name", "confirm_batch_number", "confirm_scope"):
            assert not checkbox_is_checked(html, name), (url, name)


def test_checkboxes_stay_unchecked_when_returning_to_edit(client):
    scan_id = start_scan(client)
    client.post(reverse("scanner:verify", args=[scan_id]), VERIFY_ALL)
    html = client.get(reverse("scanner:verify", args=[scan_id])).content.decode()
    assert not any(checkbox_is_checked(html, n) for n in ("confirm_product_name", "confirm_batch_number", "confirm_scope"))


def test_verify_resubmit_rematches_without_running_ocr_again(client, fake_engine):
    scan_id = start_scan(client)
    assert fake_engine.calls == 1
    first = client.get(reverse("scanner:result", args=[scan_id])).content.decode()
    assert status_of(first) == "UNCERTAIN"  # OCR chưa được xác nhận

    resp = client.post(reverse("scanner:verify", args=[scan_id]), VERIFY_ALL)
    assert resp.status_code == 302 and resp["Location"].endswith(f"/scan/result/{scan_id}/")
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "MATCHED"
    assert "VN-B015" in html and "Mở văn bản nguồn" in html
    assert "Hồ sơ gần giống" not in html  # ứng viên chỉ hiện khi UNCERTAIN

    resp = client.post(reverse("scanner:verify", args=[scan_id]),
                       {**VERIFY_ALL, "batch_number": "51700017C9"})
    assert resp.status_code == 302
    assert fake_engine.calls == 1  # chỉ đối sánh lại
    scan = services.get_scan(scan_id)
    assert scan.ocr_runs == 1 and scan.match_runs == 3
    assert scan.corrections["batch_number"] == "51700017C9"


def test_ocr_values_without_confirmation_are_uncertain(client):
    scan_id = start_scan(client)
    client.post(reverse("scanner:verify", args=[scan_id]),
                {"product_name": NAN_NAME, "batch_number": NAN_LOT, "confirm_scope": "on"})
    html = client.get(reverse("scanner:result", args=[scan_id])).content.decode()
    assert status_of(html) == "UNCERTAIN"
    assert "VERIFY_OCR_IDENTITY_AND_BATCH" in html


def test_edited_identity_requires_confirmation(client):
    scan_id = start_scan(client)
    resp = client.post(reverse("scanner:verify", args=[scan_id]),
                       {"product_name": NAN_NAME, "batch_number": "51700017C1"})
    assert resp.status_code == 400
    assert "hãy tick xác nhận" in resp.content.decode()
    assert services.get_scan(scan_id).match_runs == 1


def test_cannot_confirm_empty_field(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": NAN_NAME, "confirm_product_name": "on",
                                                   "confirm_batch_number": "on"})
    assert resp.status_code == 400
    assert "đang trống" in resp.content.decode()


@pytest.mark.parametrize("data,expected", [
    (VERIFY_ALL, "MATCHED"),
    ({**VERIFY_ALL, "batch_number": "99999999Z9"}, "NOT_MATCHED"),
    ({"product_name": NAN_NAME, "confirm_product_name": "on"}, "UNCERTAIN"),
])
def test_manual_lookup_three_statuses_with_disclaimer(client, data, expected):
    resp = client.post(reverse("scanner:manual"), data)
    assert resp.status_code == 302
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == expected
    card = re.search(r'<section class="rl-status.*?</section>', html, re.S).group(0)
    assert P.status_display(expected).headline in card
    assert DISCLAIMER_START in card  # disclaimer trong thẻ kết quả
    assert html.count(DISCLAIMER_START) >= 2  # và ở footer


def test_not_matched_never_says_safe(client):
    resp = client.post(reverse("scanner:manual"), {**VERIFY_ALL, "batch_number": "99999999Z9"})
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "NOT_MATCHED"
    without_disclaimer = html.replace(P.disclaimer("2026-12-06"), "")
    assert "an toàn" not in without_disclaimer.lower()


def test_uncertain_shows_near_candidates_and_fields_to_check(client):
    resp = client.post(reverse("scanner:manual"), {**VERIFY_ALL, "confirm_scope": ""})
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "UNCERTAIN"
    assert "VERIFY_NOTICE_SCOPE" in html and "data-fields-to-check" in html
    assert "Hồ sơ gần giống" in html and "VN-B010" in html  # cùng dòng, khác phiên bản (lô ...C1)


def test_missing_data_files_is_error_not_not_matched(client, tmp_path):
    with override_settings(RECALLLENS_DATA_DIR=tmp_path):
        services.reset_caches()
        resp = client.post(reverse("scanner:manual"), VERIFY_ALL)
    html = resp.content.decode()
    assert resp.status_code == 503
    assert status_of(html) == "ERROR"
    assert "Chưa tìm thấy" not in html


def test_unknown_or_expired_scan_returns_404(client):
    assert client.get(reverse("scanner:result", args=["0" * 32])).status_code == 404
    assert client.get(reverse("scanner:verify", args=["0" * 32])).status_code == 404


def test_scan_cache_holds_only_small_previews(client):
    scan_id = start_scan(client)
    scan = services.get_scan(scan_id)
    assert scan.image_count == 1 and len(scan.images) == 1
    assert not any(isinstance(v, (bytes, bytearray)) for v in vars(scan).values())  # không giữ ảnh gốc
    assert scan.images[0].preview[:2] == b"\xff\xd8"  # chỉ bản xem trước JPEG
