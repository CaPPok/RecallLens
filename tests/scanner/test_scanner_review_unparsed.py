"""T4.06 (KI-10): trường REVIEW_UNPARSED có ``candidates`` nhưng ``value`` rỗng (hợp đồng mục 3.2).

Trang review hiện ứng viên làm gợi ý để bấm chọn; không điền sẵn vào ô, không tick xác nhận, và dòng OCR chỉ được
đánh dấu "gợi ý chưa chắc", không tô như giá trị chính thức.
"""

import re

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from scanner_mock_data import image_bytes

from scanner import engine_client
from scanner import messages as M

HINT = ("Có chữ gần nhãn này nhưng chưa chắc là giá trị (nhãn và giá trị có thể nằm ở dòng khác, thường gặp khi "
        "chữ in dọc). Chọn gợi ý nếu đúng với bao bì, hoặc nhập tay.")

LINES = ["NSX", "27 06 27", "HSD", "27 06 28", "Lô 0725", "ACECOOK MÌ"]
POLY = [[0, 0], [100, 0], [100, 20], [0, 20]]


def field(state="MISSING", value="", candidates=(), raw=()):
    return {"value": value, "state": state, "raw": list(raw), "candidates": list(candidates), "source": "OCR"}


def cand(value, line_index):
    return {"value": value, "confidence": 0.9, "line_index": line_index}


FIELDS = {
    "product_name": {**field("SUGGESTED"), "suggestions": ["ACECOOK MÌ"]},
    "batch_number": field("AVAILABLE", "0725", [cand("0725", 4)], ["0725"]),
    "manufacture_date": field("REVIEW_UNPARSED", "", [cand("27 06 27", 1)], ["NSX"]),
    "expiry_date": field("REVIEW_UNPARSED", "", [cand("27 06 28", 3)], ["HSD"]),
    "package_size": field("AMBIGUOUS", "", [cand("65g", 5), cand("80g", 5)]),
    "manufacturer": field(),
}


def review_page(client, monkeypatch, fields=FIELDS) -> str:
    def fake(images):
        lines = [{"text": t, "confidence": 0.9, "polygon": POLY, "image_index": 0} for t in LINES]
        return {"ocr_lines": lines, "fields": fields, "seconds": 0.1}

    monkeypatch.setattr(engine_client, "extract_images", fake)
    resp = client.post(reverse("scanner:upload"), {"images": [SimpleUploadedFile("a.png", image_bytes(), "image/png")]})
    assert resp.status_code == 302
    return client.get(resp["Location"]).content.decode()


def field_block(html: str, key: str) -> str:
    start = html.index(f'data-field="{key}"')
    return html[start: html.index('data-field="', start + 10)]


def test_unparsed_candidates_are_shown_as_tentative_chips(client, monkeypatch):
    html = review_page(client, monkeypatch)
    for key, value in (("manufacture_date", "27 06 27"), ("expiry_date", "27 06 28")):
        block = field_block(html, key)
        assert f'data-fill-value="{value}"' in block, key
        assert "data-tentative" in block and "Gợi ý, chưa chắc" in block, key
    assert HINT in field_block(html, "manufacture_date")
    assert M.field_hint("expiry_date", "REVIEW_UNPARSED") == HINT


def test_unparsed_fields_stay_empty_and_unconfirmed(client, monkeypatch):
    html = review_page(client, monkeypatch)
    for key in ("manufacture_date", "expiry_date"):
        tag = re.search(rf'<input[^>]*name="{key}"[^>]*>', html).group(0)
        assert not re.search(r'value="[^"]+"', tag), tag  # ô trống, không điền sẵn
    assert not re.search(r'<input[^>]*name="confirm_[a-z_]+"[^>]*\bchecked\b', html)  # không ô xác nhận nào được tick
    assert "27 06 27" not in re.search(r'<input[^>]*name="manufacture_date"[^>]*>', html).group(0)


def test_chip_only_carries_fill_data_and_does_not_tick(client, monkeypatch):
    """Chip chỉ mang ``data-fill-*``: việc điền do người dùng bấm (kiểm JS ở test kế tiếp)."""
    html = review_page(client, monkeypatch)
    chip = re.search(r'<button[^>]*data-fill-value="27 06 27"[^>]*>', html).group(0)
    assert 'data-fill-target="id_manufacture_date"' in chip and "checked" not in chip


def test_shared_js_never_ticks_confirm_boxes():
    from pathlib import Path

    from django.contrib.staticfiles import finders

    source = Path(finders.find("common/js/app.js")).read_text("utf-8")
    assert ".checked = true" not in source and "checked=true" not in source.replace(" ", "")


def test_unparsed_ocr_lines_are_marked_tentative_not_painted_as_filled(client, monkeypatch):
    html = review_page(client, monkeypatch)
    nsx_line = re.search(r'<button[^>]*data-line="1"[^>]*>.*?</button>', html, re.S).group(0)
    assert "rl-ocr-line--other" in nsx_line and "rl-ocr-line--manufacture_date" not in nsx_line
    assert "gợi ý NSX (chưa chắc)" in nsx_line and "<strong>NSX</strong>" not in nsx_line
    hsd_line = re.search(r'<button[^>]*data-line="3"[^>]*>.*?</button>', html, re.S).group(0)
    assert "gợi ý HSD (chưa chắc)" in hsd_line and "rl-ocr-line--expiry_date" not in hsd_line
    assert 'class="rl-box rl-box--other" points="0.0,0.0 100.0,0.0 100.0,20.0 0.0,20.0" data-line="1"' in html


def test_available_candidate_is_still_painted_with_its_role(client, monkeypatch):
    html = review_page(client, monkeypatch)
    lot_line = re.search(r'<button[^>]*data-line="4"[^>]*>.*?</button>', html, re.S).group(0)
    assert "rl-ocr-line--batch_number" in lot_line and "<strong>Số lô</strong>" in lot_line
    assert "data-tentative-line" not in lot_line
    assert "data-fill-value=\"0725\"" not in field_block(html, "batch_number")  # AVAILABLE không cần chip


def test_ambiguous_candidates_still_offered_without_tentative_label(client, monkeypatch):
    block = field_block(review_page(client, monkeypatch), "package_size")
    assert 'data-fill-value="65g"' in block and 'data-fill-value="80g"' in block
    assert "data-tentative" not in block


def test_unparsed_without_candidates_has_hint_but_no_chips(client, monkeypatch):
    fields = {**FIELDS, "manufacture_date": field("REVIEW_UNPARSED", "", [], ["NSX"])}
    block = field_block(review_page(client, monkeypatch, fields), "manufacture_date")
    assert HINT in block and "data-fill-value" not in block and "data-tentative" not in block


def test_state_label_matches_contract_meaning():
    assert M.field_state("REVIEW_UNPARSED")[0] == "Thấy nhãn, chưa đọc được giá trị"
