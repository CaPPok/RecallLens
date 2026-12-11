"""Trang chủ và danh mục thu hồi: đọc snapshot thật qua read service của TV3 (T3.06, DB)."""

import csv
import re
from pathlib import Path

import pytest
from django.urls import reverse

# Danh mục đọc qua recalls.repository (list_records/get_record/get_dataset_state); catalog_db nhập snapshot thật vào DB test.
pytestmark = pytest.mark.usefixtures("catalog_db")

PROCESSED = Path(__file__).resolve().parents[2] / "data" / "processed"
DATA_FILES = {"clean": "recall_batch_clean.csv", "review": "recall_batch_review.csv", "supplement": "recall_supplement.csv"}


def csv_rows(name):
    with open(PROCESSED / name, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


CLEAN, REVIEW, SUPP = (csv_rows(n) for n in DATA_FILES.values())
ALL = CLEAN + REVIEW + SUPP


def records_on(html):
    return re.findall(r'<tr data-record="([^"]+)"', html)


def test_home_shows_actions_stats_and_disclaimer(client):
    html = client.get(reverse("scanner:home")).content.decode()
    assert reverse("scanner:upload") in html and reverse("scanner:manual") in html
    assert f"<dd>{len(CLEAN) + len(REVIEW)}</dd>" in html
    assert f"<dd>{sum(r['recall_scope'] == 'ALL_BATCHES' for r in SUPP)}</dd>" in html
    # Bản demo SSIIC (10/12): trang chủ không hiện snapshot, nguồn công bố hay disclaimer;
    # thông điệp bắt buộc chỉ nằm trên trang kết quả (quy tắc 2).
    assert "<dd>06/12/2026</dd>" not in html and "Kết quả chưa tìm thấy không xác nhận" not in html
    # Rà soát 10/12: không hình minh họa trang trí. Ngoại lệ 11/12: hình hướng dẫn tìm mã lô (có alt "Ví dụ minh họa",
    # tệp cục bộ scanner/img/) nằm trong khối hướng dẫn; ngoài khối đó vẫn không có <img>.
    outside_guide = re.sub(r"<section[^>]*data-lot-guide.*?</section>", "", html, flags=re.S)
    assert "<img" not in outside_guide
    assert all("/static/scanner/img/" in tag and 'alt="Ví dụ minh họa:' in tag for tag in re.findall(r"<img[^>]*>", html))
    assert "nổi bật" not in html


def test_search_lot_code_keeps_leading_zero(client):
    html = client.get(reverse("scanner:recall_list"), {"q": "0725"}).content.decode()
    expected = {r["record_id"] for r in ALL if any("0725" in r[c].casefold()
                                                    for c in ("product_name", "batch_number", "document_number"))}
    assert expected, "dữ liệu phải có mã 0725"
    assert any(r["batch_number"] == "0725" for r in ALL)
    count = int(re.search(r"data-result-count>(\d+)", html).group(1))
    assert count == len(expected)
    shown = set(records_on(html))
    assert shown <= expected and len(shown) == min(20, len(expected))
    assert all("0725" in r["batch_number"] for r in ALL if r["record_id"] in shown and "0725" not in r["product_name"])


def test_search_is_case_insensitive(client):
    upper = client.get(reverse("scanner:recall_list"), {"q": "NAN OPTIPRO"}).content.decode()
    lower = client.get(reverse("scanner:recall_list"), {"q": "nan optipro"}).content.decode()
    assert records_on(upper) == records_on(lower) and records_on(upper)


def test_filters_by_group_scope_and_authority(client):
    html = client.get(reverse("scanner:recall_list"), {"group": "review"}).content.decode()
    assert int(re.search(r"data-result-count>(\d+)", html).group(1)) == len(REVIEW)
    assert set(records_on(html)) == {r["record_id"] for r in REVIEW}
    assert "Cần rà soát, không dùng làm căn cứ xác nhận" in html

    html = client.get(reverse("scanner:recall_list"), {"scope": "ALL_BATCHES"}).content.decode()
    assert int(re.search(r"data-result-count>(\d+)", html).group(1)) == sum(r["recall_scope"] == "ALL_BATCHES" for r in ALL)

    authority = "Cục An toàn thực phẩm"
    html = client.get(reverse("scanner:recall_list"), {"authority": authority}).content.decode()
    assert int(re.search(r"data-result-count>(\d+)", html).group(1)) == sum(r["issuing_authority"] == authority for r in ALL)

    # Giá trị không hợp lệ bị bỏ qua, không lỗi
    assert client.get(reverse("scanner:recall_list"), {"scope": "X", "group": "Y"}).status_code == 200


def test_pagination_20_per_page_and_keeps_filters(client):
    first = client.get(reverse("scanner:recall_list"), {"group": "clean"}).content.decode()
    assert len(records_on(first)) == 20
    assert "group=clean&amp;page=2" in first
    pages = -(-len(CLEAN) // 20)
    last = client.get(reverse("scanner:recall_list"), {"group": "clean", "page": 999}).content.decode()
    assert len(records_on(last)) == len(CLEAN) - 20 * (pages - 1)
    assert f"trang {pages}/{pages}" in last


def test_mobile_cards_and_desktop_table_both_rendered(client):
    html = client.get(reverse("scanner:recall_list")).content.decode()
    assert 'class="rl-record-cards d-md-none"' in html and 'class="d-none d-md-block"' in html


def test_detail_shows_source_and_related(client):
    rec = next(r for r in CLEAN if r["batch_number"] == "51700017C2")
    html = client.get(reverse("scanner:recall_detail", args=[rec["record_id"]])).content.decode()
    assert rec["product_name"] in html and "Mở văn bản nguồn" in html and rec["source_locator"] in html
    assert rec["issuing_authority"] in html

    dup = next(r for r in ALL if r["batch_number"] == "0725")
    same_batch = [r for r in ALL if r["batch_key"] == dup["batch_key"] and r["record_id"] != dup["record_id"]]
    html = client.get(reverse("scanner:recall_detail", args=[dup["record_id"]])).content.decode()
    assert f"Hồ sơ khác cùng mã lô ({len(same_batch)})" in html


def test_review_record_is_labelled_not_evidence(client):
    rec = REVIEW[0]
    html = client.get(reverse("scanner:recall_detail", args=[rec["record_id"]])).content.decode()
    assert "data-review-warning" in html and "không dùng làm căn cứ xác nhận" in html


def test_unknown_record_is_404(client):
    assert client.get(reverse("scanner:recall_detail", args=["VN-NOPE"])).status_code == 404
