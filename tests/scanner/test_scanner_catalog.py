"""B1–B2: trang chủ và danh mục thu hồi (đọc từ data/processed qua services)."""

import csv
import re

from django.urls import reverse

from scanner import services

PROCESSED = services.ROOT / "data" / "processed"


def csv_rows(name):
    with open(PROCESSED / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


CLEAN, REVIEW, SUPP = (csv_rows(n) for n in services.DATA_FILES.values())
ALL = CLEAN + REVIEW + SUPP


def records_on(html):
    return re.findall(r'<tr data-record="([^"]+)"', html)


def test_home_shows_actions_stats_and_disclaimer(client):
    html = client.get(reverse("scanner:home")).content.decode()
    assert reverse("scanner:upload") in html and reverse("scanner:manual") in html
    assert f"<dd>{len(CLEAN) + len(REVIEW)}</dd>" in html
    assert f"<dd>{sum(r['recall_scope'] == 'ALL_BATCHES' for r in SUPP)}</dd>" in html
    assert "<dd>06/12/2026</dd>" in html
    assert "Cục An toàn thực phẩm" in html
    assert "Kết quả chưa tìm thấy không xác nhận sản phẩm an toàn" in html
    assert html.count("<svg") >= 3
