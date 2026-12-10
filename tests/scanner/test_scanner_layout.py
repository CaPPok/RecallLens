"""T4.01: route theo PLAN.md, mọi trang kế thừa base.html, Bootstrap cục bộ, banner dữ liệu mô phỏng."""

import re

import pytest
from django.contrib.staticfiles import finders
from django.urls import reverse

from scanner import messages as P
from scanner import services

# Trang chủ và danh mục đọc DB qua read service: nhập snapshot thật vào DB test.
pytestmark = pytest.mark.usefixtures("catalog_db")


@pytest.fixture
def review_id(client):
    resp = client.post(reverse("scanner:manual"), {
        "product_name": "Nestlé NAN OPTIPRO PLUS 2 800g", "batch_number": "51700017C2",
        "confirm_product_name": "on", "confirm_batch_number": "on", "confirm_scope": "on"})
    assert resp.status_code == 302
    return re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)


@pytest.fixture
def record_id():
    return services.recall_records()[0]["record_id"]


def test_route_paths_follow_plan(review_id, record_id):
    assert reverse("scanner:home") == "/"
    assert reverse("scanner:upload") == "/scan/"
    assert reverse("scanner:verify", args=[review_id]) == f"/scan/review/{review_id}/"
    assert reverse("scanner:result", args=[review_id]) == f"/scan/result/{review_id}/"
    assert reverse("scanner:manual") == "/lookup/"
    assert reverse("scanner:recall_list") == "/catalog/"
    assert reverse("scanner:recall_detail", args=[record_id]) == f"/catalog/{record_id}/"


def test_every_route_returns_200_and_extends_base(client, review_id, record_id):
    urls = ["/", "/scan/", f"/scan/review/{review_id}/", f"/scan/result/{review_id}/", "/lookup/", "/catalog/",
            f"/catalog/{record_id}/"]
    for url in urls:
        resp = client.get(url)
        assert resp.status_code == 200, url
        assert "base.html" in [t.name for t in resp.templates], url
        assert '<meta name="viewport"' in resp.content.decode(), url


def test_bootstrap_is_local_not_cdn(client):
    html = client.get("/").content.decode()
    assert not re.search(r'<(?:link|script)[^>]+(?:href|src)="(?:https?:)?//', html)
    assert "cdn.jsdelivr" not in html
    for rel in ("common/vendor/bootstrap/css/bootstrap.min.css", "common/vendor/bootstrap/js/bootstrap.bundle.min.js",
                "common/css/tokens.css", "common/css/app.css"):
        assert finders.find(rel), rel
        assert f"/static/{rel}" in html, rel


def test_tokens_live_in_tokens_css():
    tokens = pathlib_text("common/css/tokens.css")
    app = pathlib_text("common/css/app.css")
    for name in ("--rl-matched", "--rl-not-matched", "--rl-uncertain", "--rl-text-base", "--rl-space-4"):
        assert name + ":" in tokens
    assert ":root" not in app


def pathlib_text(rel):
    from pathlib import Path
    return Path(finders.find(rel)).read_text("utf-8")


def test_three_statuses_have_distinct_text_label_and_icon():
    shown = [P.status_display(c) for c in ("MATCHED", "NOT_MATCHED", "UNCERTAIN")]
    assert len({d.label for d in shown}) == 3 and len({d.icon for d in shown}) == 3
    assert all(d.label.strip() and d.icon.strip() for d in shown)


def test_mock_banner_only_when_engine_is_mock(client, settings):
    settings.RECALLLENS_ENGINE = "mock"
    html = client.get("/").content.decode()
    assert "data-mock-banner" in html and "DỮ LIỆU MÔ PHỎNG" in html
    settings.RECALLLENS_ENGINE = "real"
    html = client.get("/").content.decode()
    assert "data-mock-banner" not in html and "DỮ LIỆU MÔ PHỎNG" not in html


def test_demo_pages_have_no_snapshot_or_footer(client):
    # Bản demo SSIIC (10/12): bỏ snapshot (chip, thanh trái, dải) và footer; thông điệp bắt buộc chỉ ở trang kết quả.
    for url in ("/", "/scan/", "/lookup/", "/catalog/"):
        html = client.get(url).content.decode()
        for marker in ("rl-snapshot-strip", "rl-snapshot-chip", "rl-rail__foot", "rl-footer"):
            assert marker not in html, (url, marker)
        assert "Kết quả chưa tìm thấy không xác nhận" not in html, url


def test_fonts_and_shell_assets_are_local(client):
    html = client.get("/").content.decode()
    for rel in ("common/css/fonts.css", "common/css/shell.css", "common/vendor/fonts/plus-jakarta-sans-latin-600-normal.woff2",
                "common/vendor/fonts/plus-jakarta-sans-vietnamese-600-normal.woff2"):
        assert finders.find(rel), rel
    assert "fonts.googleapis" not in html and "fonts.gstatic" not in html
    # Điều hướng: thanh trái (laptop) và thanh tab dưới (điện thoại) cùng trỏ tới route thật.
    assert 'class="rl-rail"' in html and 'class="rl-tabbar"' in html
    assert html.count('aria-current="page"') == 2  # Trang chủ ở cả hai thanh
