"""T4.08 / KI-12: gợi ý tên sản phẩm (``<datalist>``) ở trang tra cứu thủ công."""
from __future__ import annotations

import re
from html import unescape

import pytest
from django.urls import reverse

from scanner import engine_client, services

REAL_NAME = "Nestlé NAN INFINIPRO A2 1 400g"  # có trong snapshot 06/12/2026 (data/processed)


@pytest.fixture(autouse=True)
def _reset_names_cache():
    services._names = None
    yield
    services._names = None


def lookup_html(client) -> str:
    resp = client.get(reverse("scanner:manual"))
    assert resp.status_code == 200
    return resp.content.decode()


def options(html: str) -> list[str]:
    block = re.search(r'<datalist id="product-names">(.*?)</datalist>', html, re.S)
    assert block, "thiếu <datalist id=product-names>"
    return [unescape(v) for v in re.findall(r'<option value="([^"]*)">', block.group(1))]


def test_lookup_has_datalist_and_name_input_points_to_it(client):
    html = lookup_html(client)
    name_input = re.search(r'<input[^>]*name="product_name"[^>]*>', html).group(0)
    assert 'list="product-names"' in name_input
    assert options(html)  # mock: có tên mẫu


def test_mock_lookup_suggests_mock_dataset_names_sorted(client):
    names = options(lookup_html(client))
    assert "SẢN PHẨM MẪU A" in names and "KẸO DẺO MẪU E" in names and "NƯỚC TƯƠNG MẪU D" in names
    assert names == sorted(names, key=lambda n: (n.casefold(), n))


def test_real_csv_lookup_suggests_real_names_unique_and_nonempty(client, settings):
    settings.RECALLLENS_ENGINE = "real"
    settings.RECALLLENS_DATASET = "csv"
    names = options(lookup_html(client))
    assert REAL_NAME in names
    assert len(names) == len(set(names)) and all(n.strip() for n in names)
    assert len(names) > 100  # snapshot thật có hàng trăm tên khác nhau


def test_names_are_deduplicated_across_groups_and_blank_dropped(client, monkeypatch):
    row = lambda n: {"product_name": n}  # noqa: E731
    dataset = {"clean": [row("B sữa"), row("A kẹo"), row("")], "review": [row("A kẹo"), row("  b sữa  ")],
               "supplement": [row("C bánh"), {"product_name": None}, {}], "version": "t-1"}
    monkeypatch.setattr(engine_client, "load_dataset", lambda: dataset)
    names = options(lookup_html(client))
    assert names == ["A kẹo", "B sữa", "b sữa", "C bánh"]  # trùng chính xác bị gộp, rỗng bị bỏ, A-Z


def test_names_are_cached_per_dataset_version(monkeypatch):
    calls = {"n": 0}

    def versioned(version, name):
        def load():
            calls["n"] += 1
            return {"clean": [{"product_name": name}], "review": [], "supplement": [], "version": version}
        return load

    monkeypatch.setattr(engine_client, "load_dataset", versioned("v1", "Tên một"))
    assert services.product_names() == ["Tên một"]
    monkeypatch.setattr(engine_client, "load_dataset", versioned("v1", "Tên khác nhưng cùng version"))
    assert services.product_names() == ["Tên một"]  # cùng version: dùng cache
    monkeypatch.setattr(engine_client, "load_dataset", versioned("v2", "Tên hai"))
    assert services.product_names() == ["Tên hai"]  # version mới: làm mới


def test_dataset_error_gives_no_suggestions_but_page_still_works(client, monkeypatch):
    def boom():
        raise engine_client.EngineError("DATASET_LOAD_FAILED", "x")

    monkeypatch.setattr(engine_client, "load_dataset", boom)
    html = lookup_html(client)
    assert options(html) == []


def test_datalist_only_suggests_never_fills_or_ticks(client):
    html = lookup_html(client)
    name_input = re.search(r'<input[^>]*name="product_name"[^>]*>', html).group(0)
    assert "value=" not in name_input  # ô tên vẫn trống
    for box in re.findall(r'<input[^>]*type="checkbox"[^>]*>', html):
        assert "checked" not in box  # không ô xác nhận nào tự tick
    for key in ("batch_number", "manufacture_date", "expiry_date"):
        assert "value=" not in re.search(rf'<input[^>]*name="{key}"[^>]*>', html).group(0)


def test_datalist_escapes_html_in_names(client, monkeypatch):
    monkeypatch.setattr(engine_client, "load_dataset", lambda: {
        "clean": [{"product_name": 'Kẹo "A" <b>&</b>'}], "review": [], "supplement": [], "version": "esc"})
    html = lookup_html(client)
    assert "<b>" not in re.search(r"<datalist.*?</datalist>", html, re.S).group(0)
    assert options(html) == ['Kẹo "A" <b>&</b>']


def test_review_page_name_input_has_no_datalist():
    """Phạm vi T4.08 là /lookup/; form của trang xác minh ảnh không đổi."""
    from scanner import forms

    assert "list" not in forms.VerificationForm().fields["product_name"].widget.attrs
