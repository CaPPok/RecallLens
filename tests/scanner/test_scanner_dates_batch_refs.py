"""v0.5 on the UI: OCR-line fill for NSX/HSD uses engine_client.parse_date; result page lists same-lot records."""
import json
import re

import pytest
from django.urls import reverse

from scanner import services
from test_scanner_verify_tools import start, verify_html


@pytest.mark.parametrize("text,iso", [("09 06.2027", "2027-06-09"), ("NSX: 020426", "2026-04-02"),
                                      ("NSX 02 04 26", "2026-04-02"), ("HSD: 02.04.26", "2026-04-02"),
                                      ("06/2027", ""), ("2027", ""), ("31/02/2026", "")])
def test_line_fill_uses_engine_date_parser(text, iso):
    assert services._iso_date(text) == iso


def test_date_line_fills_both_nsx_and_hsd(client, fake_engine):
    fake_engine.lines = [{"text": t, "confidence": 0.9, "polygon": []}
                         for t in ("NSX", "19.06.2025", "09 06.2027", "51700017C2 / 04:10")]   # VN_001
    html = verify_html(client, start(client))
    fills = json.loads(re.search(r'<script id="rl-line-fill" type="application/json">(.*?)</script>', html, re.S).group(1))
    # T4.07: the UI shows and fills dates as dd/mm/yyyy (the engine still receives ISO)
    assert fills["2"]["manufacture_date"] == fills["2"]["expiry_date"] == "09/06/2027"
    assert fills["1"]["manufacture_date"] == fills["1"]["expiry_date"] == "19/06/2025"
    for name in ("confirm_product_name", "confirm_batch_number", "confirm_scope"):
        assert "checked" not in re.search(rf'<input[^>]*name="{name}"[^>]*>', html).group(0)


def _result(client, name, lot):
    resp = client.post(reverse("scanner:manual"), {"product_name": name, "batch_number": lot,
                                                   "confirm_product_name": "on", "confirm_batch_number": "on",
                                                   "confirm_scope": "on"})
    return client.get(resp["Location"]).content.decode()


def test_same_lot_other_name_shows_reference_section(client):
    # mock data: lot 0001 belongs to BÁNH QUY MẪU B; the name typed is SẢN PHẨM MẪU A (lot 0725)
    html = _result(client, "SẢN PHẨM MẪU A", "0001")
    assert "Chưa thấy trong dữ liệu đã thu thập" in html     # status unchanged: NOT_MATCHED
    section = re.search(r'<section[^>]*data-batch-refs.*?</section>', html, re.S).group(0)
    assert "Hồ sơ thu hồi có cùng số lô (1)" in section and "VN-B-MAU-002" in section
    assert "không phải kết luận" in section


def test_no_reference_section_when_matched(client):
    html = _result(client, "SẢN PHẨM MẪU A", "0725")
    assert "data-batch-refs" not in html
