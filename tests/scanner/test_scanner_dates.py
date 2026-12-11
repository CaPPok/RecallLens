"""T4.07: ngày hiển thị và nhập dạng dd/mm/yyyy; giá trị gửi sang engine vẫn là ISO (YYYY-MM-DD)."""

import json
import re
from datetime import date

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from scanner_mock_data import A_NAME, CONFIRM, UNCONFIRMED, image_bytes, stored_review

from scanner import engine_client, forms
from scanner import messages as M
from scanner.templatetags.scanner_tags import vn_date

ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
TICKS = CONFIRM  # v0.8: một nút xác nhận tên + mã lô (phạm vi hỏi ở trang kết quả)
POLY = [[0, 0], [100, 0], [100, 20], [0, 20]]


def f(state="MISSING", value="", candidates=(), raw=()):
    return {"value": value, "state": state, "raw": list(raw), "candidates": list(candidates), "source": "OCR"}


FIELDS = {
    "product_name": {**f("SUGGESTED"), "suggestions": []},
    "batch_number": f(),
    "manufacture_date": f("AVAILABLE", "2026-10-27", [{"value": "2026-10-27", "confidence": 0.9, "line_index": 0}],
                          ["27 10 26"]),
    "expiry_date": f("AMBIGUOUS", "", [{"value": "2027-06-09", "confidence": 0.8, "line_index": 1},
                                       {"value": "2027-07-09", "confidence": 0.8, "line_index": 1}]),
    "package_size": f(),
    "manufacturer": f(),
}


def review_html(client, monkeypatch) -> str:
    def fake(images):
        lines = [{"text": t, "confidence": 0.9, "polygon": POLY, "image_index": 0}
                 for t in ("NSX 27/10/2026", "HSD 09/06/2027")]
        return {"ocr_lines": lines, "fields": FIELDS, "seconds": 0.1}

    monkeypatch.setattr(engine_client, "extract_images", fake)
    resp = client.post(reverse("scanner:upload"), {"images": [SimpleUploadedFile("a.png", image_bytes(), "image/png")]})
    return client.get(resp["Location"]).content.decode()


# ------------------------------------------------------------------ form


@pytest.mark.parametrize("text", ["27/10/2026", "2026-10-27", "27-10-2026"])
@pytest.mark.parametrize("form_cls", [forms.VerificationForm, forms.ManualLookupForm])
def test_form_accepts_three_date_formats_and_keeps_iso_for_engine(form_cls, text):
    form = form_cls({"product_name": A_NAME, "manufacture_date": text, **UNCONFIRMED})
    assert form.is_valid(), form.errors
    assert form.cleaned_data["manufacture_date"] == date(2026, 10, 27)
    assert form.corrections()["manufacture_date"] == "2026-10-27"  # engine nhận ISO như cũ


@pytest.mark.parametrize("text, expected", [("19.06.2025", date(2025, 6, 19)), ("13/08/25", date(2025, 8, 13))])
@pytest.mark.parametrize("form_cls", [forms.VerificationForm, forms.ManualLookupForm])
@pytest.mark.parametrize("key", ["manufacture_date", "expiry_date"])
def test_form_accepts_unlabeled_chip_dates_of_contract_v04(form_cls, key, text, expected):
    form = form_cls({"product_name": A_NAME, key: text, **UNCONFIRMED})
    assert form.is_valid(), form.errors
    assert form.cleaned_data[key] == expected
    assert form.corrections()[key] == expected.isoformat()  # engine vẫn nhận ISO


def test_unlabeled_chip_date_is_shown_as_dd_mm_yyyy_after_submit():
    form = forms.VerificationForm({"product_name": A_NAME, "manufacture_date": "13/08/25", **UNCONFIRMED})
    assert form.is_valid()
    assert M.display_value("manufacture_date", form.corrections()["manufacture_date"]) == "13/08/2025"


def test_form_rejects_invalid_date():
    form = forms.ManualLookupForm({"product_name": A_NAME, "manufacture_date": "31/02/2026"})
    assert not form.is_valid() and "manufacture_date" in form.errors


@pytest.mark.parametrize("form_cls", [forms.VerificationForm, forms.ManualLookupForm])
def test_date_widget_is_text_input_showing_dd_mm_yyyy(form_cls):
    form = form_cls(initial={"manufacture_date": "2026-10-27", "expiry_date": "2027-06-09"})
    html = str(form["manufacture_date"]) + str(form["expiry_date"])
    assert 'value="27/10/2026"' in html and 'value="09/06/2027"' in html
    assert 'type="date"' not in html and 'placeholder="dd/mm/yyyy"' in html and 'inputmode="text"' in html


def test_bound_form_keeps_what_the_user_typed():
    form = forms.ManualLookupForm({"product_name": A_NAME, "manufacture_date": "27/10/2026"})
    assert 'value="27/10/2026"' in str(form["manufacture_date"])


# ------------------------------------------------------------------ giao diện review


def test_review_page_shows_ocr_dates_as_dd_mm_yyyy_with_matching_chips(client, monkeypatch):
    html = review_html(client, monkeypatch)
    nsx = re.search(r'<input[^>]*name="manufacture_date"[^>]*>', html).group(0)
    assert 'value="27/10/2026"' in nsx and 'type="date"' not in nsx
    for value in ("09/06/2027", "09/07/2027"):  # chip gợi ý ngày: bấm vào điền đúng định dạng của ô
        assert f'data-fill-value="{value}"' in html
        assert re.search(rf'data-fill-value="{value}"[^>]*>\s*{value}\s*</button>', html)
    assert 'data-fill-value="2027-06-09"' not in html
    fills = json.loads(re.search(r'<script id="rl-line-fill" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert fills["1"]["expiry_date"] == "09/06/2027" and fills["0"]["manufacture_date"] == "27/10/2026"
    assert not ISO.search(re.search(r'<form.*?</form>', html, re.S).group(0))


def test_batch_number_that_looks_like_a_date_is_not_reformatted():
    assert M.display_value("batch_number", "2026-10-27") == "2026-10-27"
    assert M.display_value("manufacture_date", "2026-10-27") == "27/10/2026"
    assert M.display_value("manufacture_date", "27 10 26") == "27 10 26"  # chữ OCR không ISO: giữ nguyên


def test_vn_date_filter():
    assert vn_date("2026-12-06") == "06/12/2026"
    assert vn_date("06/12/2026") == "06/12/2026" and vn_date("2026-12") == "2026-12"
    assert vn_date("") == "" and vn_date(None) == ""


# ------------------------------------------------------------------ gửi engine và trang kết quả


def test_engine_still_receives_iso_and_result_page_shows_dd_mm_yyyy(client, monkeypatch):
    seen = []
    real = engine_client.decide

    def spy(fields, corrections, confirmations, dataset, *, input_source="OCR"):
        seen.append(dict(corrections))
        return real(fields, corrections, confirmations, dataset, input_source=input_source)

    monkeypatch.setattr(engine_client, "decide", spy)
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "batch_number": "0725",
                                                    "manufacture_date": "01/01/2026", "expiry_date": "01/01/2027", **TICKS})
    assert resp.status_code == 302
    assert seen[0]["manufacture_date"] == "2026-01-01" and seen[0]["expiry_date"] == "2027-01-01"
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    assert stored_review(client, rid)["corrections"]["manufacture_date"] == "2026-01-01"
    html = client.get(resp["Location"]).content.decode()
    assert "01/01/2026" in html and "01/01/2027" in html
    assert not ISO.search(re.sub(r"2026-12-06|fixture-1", "", html))


def test_comparison_table_marks_equal_dates_as_match(client):
    """Bản ghi mock có NSX 01/01/2026: nhập đúng ngày đó thì dòng NSX là "Khớp" (không lệch vì khác định dạng)."""
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "batch_number": "0725",
                                                    "manufacture_date": "01/01/2026", **TICKS})
    html = client.get(resp["Location"]).content.decode()
    row = re.search(r"<tr[^>]*>(?:(?!</tr>).)*Ngày sản xuất(?:(?!</tr>).)*</tr>", html, re.S)
    assert row and "Khớp" in row.group(0)


# ------------------------------------------------------------------ danh mục


@pytest.mark.usefixtures("catalog_db")
def test_catalog_list_detail_and_home_have_no_iso_dates(client):
    from scanner import services

    rows = services.recall_records()
    dated = next(r for r in rows if re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("notice_date", "")))
    pages = {
        "list": client.get(reverse("scanner:recall_list"), {"q": dated["product_name"]}).content.decode(),
        "detail": client.get(reverse("scanner:recall_detail", args=[dated["record_id"]])).content.decode(),
        "home": client.get(reverse("scanner:home")).content.decode(),
    }
    for name, html in pages.items():
        body = html[html.index("<main"):] if "<main" in html else html
        assert not ISO.search(body), (name, ISO.search(body).group(0))
    assert M.format_date(dated["notice_date"]) in pages["list"] and M.format_date(dated["notice_date"]) in pages["detail"]


# ------------------------------------------------------------------ bàn phím và nút lịch (fix/tv4-date-picker)


@pytest.mark.parametrize("form_cls", [forms.VerificationForm, forms.ManualLookupForm])
@pytest.mark.parametrize("key", ["manufacture_date", "expiry_date"])
def test_form_accepts_eight_digits_without_separator(form_cls, key):
    form = form_cls({"product_name": A_NAME, key: "27102026"})
    assert form.is_valid(), form.errors
    assert form.cleaned_data[key] == date(2026, 10, 27)
    assert form.corrections()[key] == "2026-10-27"  # engine vẫn nhận ISO


def _date_inputs(html: str, key: str) -> tuple[str, str]:
    text = re.search(rf'<input[^>]*name="{key}"[^>]*>', html).group(0)
    native = re.search(rf'<input type="date"[^>]*data-date-for="id_{key}"[^>]*>', html)
    assert native, f"thiếu input type=date đi kèm {key}"
    return text, native.group(0)


def _assert_picker(html: str) -> None:
    for key in ("manufacture_date", "expiry_date"):
        text, native = _date_inputs(html, key)
        assert 'inputmode="text"' in text and 'type="date"' not in text  # ô gửi đi vẫn là ô chữ
        assert "name=" not in native  # input lịch không được gửi lên server
    assert html.count('type="date"') == 2  # chỉ NSX và HSD
    assert re.search(r'<span class="rl-date__btn" data-date-picker hidden>', html)  # tắt JS: nút lịch ẩn
    assert "scanner/verify.js" in html and "scanner/date.css" in html
    for box in re.findall(r'<input[^>]*type="checkbox"[^>]*>', html):
        assert "checked" not in box


def test_lookup_has_calendar_picker_next_to_date_inputs(client):
    resp = client.get(reverse("scanner:manual"))
    assert resp.status_code == 200
    _assert_picker(resp.content.decode())


def test_review_has_calendar_picker_next_to_date_inputs(client, monkeypatch):
    _assert_picker(review_html(client, monkeypatch))


def test_verify_js_picker_writes_dd_mm_yyyy_and_never_ticks():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[2] / "app" / "scanner" / "static" / "scanner" / "verify.js").read_text("utf-8")
    picker = js.split("(function () {")[1]  # khối nút lịch, trước khối OCR
    assert 'r[3] + "/" + r[2] + "/" + r[1]' in picker  # ghi dd/mm/yyyy vào ô chữ
    assert "checked" not in picker and "fillField" not in picker  # không đụng ô xác nhận
