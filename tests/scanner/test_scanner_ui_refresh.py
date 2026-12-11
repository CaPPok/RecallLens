"""Giao diện 11/12 (theo brief thiết kế): dải ngày văn bản, thẻ tóm tắt kết quả, tra cứu dạng thẻ, khung chụp.

Kiểm tra phần dữ liệu: dải ngày chỉ dùng ngày có thật trong dữ liệu, thẻ kết quả chỉ lặp lại giá trị đã dùng và
nhãn trạng thái của messages.py, không có chữ "an toàn" cho NOT_MATCHED (AGENTS.md quy tắc 2).
"""

import re

import pytest
from django.urls import reverse
from test_scanner_result import CASES, LABELS, result_html

from scanner import views


def test_notice_strip_uses_only_dates_present_in_data():
    rows = [{"notice_date": d} for d in
            ("2026-01-09", "2026-01-09", "2025-07-11", "", "07/2026", "2026-07-14")] + [{"notice_date_norm": "2024-01-18"}]
    days = views._notice_strip(rows)
    assert [d["iso"] for d in days] == ["2024-01-18", "2025-07-11", "2026-01-09", "2026-07-14"]
    assert [d["rows"] for d in days] == [1, 1, 2, 1]
    assert [d["latest"] for d in days] == [False, False, False, True]
    assert days[-1]["label"] == "14/07/2026" and days[-1]["day"] == "14" and days[-1]["month"] == "Th7"


def test_notice_strip_keeps_last_seven_days_and_handles_empty():
    rows = [{"notice_date": f"2026-0{m}-01"} for m in range(1, 10)]
    days = views._notice_strip(rows)
    assert len(days) == 7 and days[0]["iso"] == "2026-03-01" and days[-1]["iso"] == "2026-09-01"
    assert views._notice_strip([]) == []


def test_home_strip_is_not_a_calendar_or_notification(client):
    html = client.get("/").content.decode()
    if "rl-daystrip" in html:
        strip = re.search(r'<nav class="rl-daystrip".*?</nav>', html, re.S).group(0)
        assert "Văn bản thu hồi gần nhất trong dữ liệu" in strip
        assert strip.count('aria-current="date"') == 1
    for word in ("Xin chào, Minh", "thông báo mới", "Đã quét", "An toàn"):
        assert word not in html


@pytest.mark.parametrize("status", list(CASES))
def test_result_summary_repeats_status_label_and_used_values(client, status):
    html = result_html(client, CASES[status])
    verdict = re.search(r'<section class="rl-verdict.*?</section>', html, re.S).group(0)
    assert LABELS[status] in verdict
    assert "an toàn" not in verdict.lower()
    cards = re.search(r'<div class="rl-idcards rl-idcards--2">.*?</div>\s*<div class="rl-idcards rl-idcards--3">', html, re.S)
    assert cards and "Số lô" in cards.group(0) and "Hạn sử dụng" in cards.group(0)
    if "batch_number" in CASES[status]:
        assert CASES[status]["batch_number"] in cards.group(0)
    # Tra cứu thủ công không có ảnh: không có thẻ ảnh, ô trống ghi "Không nhập" (không phải "Chưa rõ" của OCR).
    assert "has-photo" not in verdict and "Không nhập" in html


def test_matched_result_still_has_no_manual_or_reverify_buttons(client):
    html = result_html(client, CASES["MATCHED"])
    assert ">Nhập tay</a>" not in html and ">Xác minh lại</a>" not in html


def test_manual_lookup_is_a_sheet_with_cancel_and_submit(client):
    html = client.get(reverse("scanner:manual")).content.decode()
    assert 'class="rl-sheet"' in html and ">Hủy</a>" in html and ">Xác nhận thông tin</label>" in html
    assert re.search(r'<span class="rl-idle-label">Đối chiếu</span>', html)
    assert 'form="rl-manual-form"' in html


def test_upload_page_has_camera_dialog_but_keeps_native_inputs(client):
    html = client.get(reverse("scanner:upload")).content.decode()
    assert "<dialog" in html and "data-camera" in html and "Chụp rõ tên sản phẩm, số lô và NSX/HSD" in html
    assert 'capture="environment"' in html and 'id="id_library"' in html


# ---------------------------------------------------------------- Hướng dẫn tìm mã lô (GUIDE-01..15)
from pathlib import Path  # noqa: E402

from django.conf import settings as dj_settings  # noqa: E402

GUIDE_IMAGES = ("lot-can-bottom.svg", "lot-bottle-cap.svg", "lot-pouch-seal.svg", "barcode-example.svg")


def guide_html(client) -> tuple[str, str]:
    html = client.get("/").content.decode()
    guide = re.search(r"<section[^>]*data-lot-guide.*?</section>", html, re.S).group(0)
    return html, guide


def test_guide_sits_right_below_the_scan_hero(client):
    html, _ = guide_html(client)
    hero_end = html.index("</section>", html.index('class="rl-hero"'))
    assert hero_end < html.index("data-lot-guide") < html.index("rl-tiles-title")


def test_guide_has_required_vietnamese_copy(client):
    _, guide = guide_html(client)
    # Nội dung đã duyệt 11/12 ("Cách chụp bao bì để kiểm tra").
    for text in (
        "Cách chụp bao bì để kiểm tra",
        "Tìm mã lô", "Chụp rõ thông tin", "Kiểm tra rồi xác nhận",
        "Tìm chữ <strong>LOT, BATCH hoặc Số lô</strong> ở đáy, nắp hay mép bao bì.",
        "Mã lô không phải ngày hết hạn hoặc mã vạch.",
        "Chụp tên sản phẩm và chụp gần mã lô. Giữ máy chắc, tránh ánh sáng làm lóa chữ.",
        "So thông tin trên màn hình với bao bì và sửa chỗ đọc sai.",
        "Giữ số <strong>0</strong> ở đầu; chú ý chữ <strong>O</strong> và số <strong>0</strong>, chữ <strong>I</strong> và số <strong>1</strong>.",
        "Chỉ xác nhận khi đọc rõ.",
        "Thông tin cần chụp rõ nếu có:",
        "Xem hình hướng dẫn",
        "Không thấy hoặc không đọc rõ mã lô?",
        "<strong>Đừng đoán mã.</strong>",
        "Nếu thiếu thông tin, hệ thống có thể chưa đưa ra kết luận.",
    ):
        assert text in guide, text
    # Ô trợ giúp là <details> gốc: mở được bằng bàn phím, không cần JS, không có popup bắt buộc.
    assert "<details" in guide and "<summary>" in guide and "modal" not in guide


def test_guide_example_codes_are_exact_and_keep_leading_zeros(client):
    _, guide = guide_html(client)
    assert "<code>LOT: 0001A</code>" in guide and "<code>NSX: 10/11/2026</code>" in guide
    assert "<code>HSD: 10/11/2027</code>" in guide
    for label in ("Mã lô</strong> — giữ đủ các số 0 ở đầu", "Ngày sản xuất", "Hạn sử dụng",
                  "Không phải mã lô", "Ví dụ trên bao bì", "Hình minh họa."):
        assert label in guide, label
    for wrong in ("LOT: 1A", "LOT: 001A", "LOT: O001A", "LOT: OOO1A"):
        assert wrong not in guide, wrong
    # Không minh họa thay O->0, I->1 tự động; không mô tả ô xác nhận như công tắc khớp chính xác/gần đúng.
    lowered = guide.lower()
    for phrase in ("tự động đổi", "tự sửa", "khớp gần đúng", "so khớp mờ", "an toàn"):
        assert phrase not in lowered, phrase


def test_guide_actions_use_existing_routes(client):
    _, guide = guide_html(client)
    assert re.search(rf'href="{reverse("scanner:upload")}"[^>]*>.*?Chụp ảnh</a>', guide, re.S)
    assert re.search(rf'href="{reverse("scanner:manual")}"[^>]*>.*?Nhập thông tin</a>', guide, re.S)
    assert client.get(reverse("scanner:upload")).status_code == 200
    assert client.get(reverse("scanner:manual")).status_code == 200


def test_guide_images_are_local_with_alt_and_text_equivalents(client):
    _, guide = guide_html(client)
    imgs = re.findall(r"<img[^>]*>", guide)
    assert len(imgs) == 4
    for tag in imgs:
        assert re.search(r'alt="Ví dụ minh họa: [^"]+"', tag), tag
        assert "http" not in tag  # không CDN
    root = Path(dj_settings.BASE_DIR) / "scanner" / "static" / "scanner" / "img"
    for name in GUIDE_IMAGES:
        svg = (root / name).read_text(encoding="utf-8")
        assert f"scanner/img/{name}" in guide
        assert svg.startswith("<svg") and "<title" in svg and "http://" not in svg.replace("http://www.w3.org/2000/svg", "")
        assert "<script" not in svg
    # Ảnh hỏng vẫn còn chữ: tên ba vị trí nằm ngoài ảnh.
    for place in ("Đáy hộp, lon", "Nắp, cổ chai", "Mép túi"):
        assert place in guide


# ---------------------------------------------------------------- Trang chủ rút gọn (11/12, quyết định của nhóm)


@pytest.mark.usefixtures("catalog_db")
def test_home_hierarchy_scan_manual_guide_search_data(client):
    html = client.get("/").content.decode()
    # 11/12: bỏ liên kết nhập tay riêng dưới thẻ chụp; nhập tay qua nút trong hướng dẫn và tab «Tra cứu».
    assert "data-manual-link" not in html
    order = [html.index('class="rl-hero"'), html.index("data-lot-guide"),
             html.index('class="rl-panel rl-quick-search"'), html.index("data-dataset-info")]
    assert order == sorted(order)
    assert ">Chụp ảnh</label>" in html and "Chụp ảnh OCR" not in html
    assert "rl-ring" not in html and "data-hero-metrics" not in html and "%" not in html.split("data-lot-guide")[0].split('class="rl-hero"')[1]
    # Số liệu dữ liệu nằm trong <details> đóng sẵn; hình minh họa cũng trong <details> (không cần JS để mở).
    assert re.search(r'<details class="rl-panel rl-datainfo" data-dataset-info>', html)
    assert re.search(r'<details[^>]*data-lot-figures>', html)
    assert "rl-fallback" not in html and 'class="rl-tiles"' not in html
    assert "{#" not in html and "#}" not in html  # chú thích template không lộ ra trang


@pytest.mark.usefixtures("catalog_db")
def test_home_scan_form_keeps_route_method_csrf_and_inputs(client):
    html = client.get("/").content.decode()
    form = re.search(r"<form method=\"post\" action=\"/scan/\" enctype=\"multipart/form-data\" data-home-scan>.*?</form>",
                     html, re.S).group(0)
    assert 'name="csrfmiddlewaretoken"' in form
    assert form.count('name="images"') == 2 and 'capture="environment"' in form and "multiple" in form
    assert html.count('href="/lookup/"') >= 2  # tab «Tra cứu» + nút «Nhập thông tin» trong hướng dẫn


@pytest.mark.usefixtures("catalog_db")
def test_home_upload_behaviour_unchanged(client):
    from scanner_mock_data import image_bytes  # noqa: PLC0415
    from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: PLC0415

    resp = client.post("/scan/", {"images": [SimpleUploadedFile("a.png", image_bytes(), "image/png")]})
    assert resp.status_code == 302 and "/scan/review/" in resp["Location"]
