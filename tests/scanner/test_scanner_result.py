"""T4.04: trang kết quả hoàn chỉnh (engine mock): nhãn, bảng evidence, nút UNCERTAIN, lỗi kỹ thuật, thông điệp bắt buộc."""

import re

import pytest
from django.urls import reverse
from scanner_mock_data import (A_ID, A_LOT, A_NAME, ALL_BATCHES_NAME, CONDITIONAL_NAME, CONFIRM, UNCONFIRMED,
                               submit)

from scanner import engine_client
from scanner import messages as M
from src.modeling.app_contract import EngineError

DISCLAIMER = M.disclaimer("fixture-1")
LABELS = {"MATCHED": "Khớp hồ sơ thu hồi", "NOT_MATCHED": "Chưa thấy trong dữ liệu đã thu thập",
          "UNCERTAIN": "Cần xác minh"}

# v0.8 (hợp đồng mục 4.8): một nút xác nhận tên + mã lô; MATCHED cần thêm câu trả lời «Phù hợp» cho hồ sơ đang hiện.
CASES = {
    "MATCHED": {"product_name": A_NAME, "batch_number": A_LOT, **CONFIRM},
    "NOT_MATCHED": {"product_name": A_NAME, "batch_number": "0999", **CONFIRM},
    "UNCERTAIN": {"product_name": A_NAME, **CONFIRM},
}


def result_html(client, data, scope="APPLIES") -> str:
    """Gửi tra cứu; nếu kết quả hỏi phạm vi thì trả lời ``scope`` (như người dùng bấm nút)."""
    resp = submit(client, reverse("scanner:manual"), data, scope=scope)
    assert resp.status_code == 302
    return client.get(resp["Location"]).content.decode()


def status_card(html: str) -> str:
    return re.search(r'<section class="rl-status.*?</section>', html, re.S).group(0)


def test_status_labels_follow_plan():
    assert {c: M.status_display(c).label for c in LABELS} == LABELS


@pytest.mark.parametrize("status", list(CASES))
def test_each_status_shows_label_reason_and_mandatory_message(client, status):
    html = result_html(client, CASES[status])
    card = status_card(html)
    assert f'data-status="{status}"' in card and LABELS[status] in card
    assert "data-disclaimer" in card and M.reason_display(None).text  # sanity
    if status == "NOT_MATCHED":  # rà soát 10/12: nhãn + một câu (lý do) + mã lý do + thông điệp bắt buộc
        assert "Lý do:" not in card and "Mã lý do:" in card and M.status_display(status).advice not in card
    else:
        assert "Lý do:" in card
    assert DISCLAIMER in card  # thông điệp bắt buộc kèm phiên bản dữ liệu thật, không phải chuỗi cứng
    other = [label for s, label in LABELS.items() if s != status]
    assert not any(label in card for label in other)


@pytest.mark.parametrize("status", list(CASES))
def test_no_safe_wording_outside_mandatory_message(client, status):
    html = result_html(client, CASES[status])
    assert "an toàn" not in html.replace(DISCLAIMER, "").lower()


def test_matched_has_evidence_table_with_source_columns(client):
    html = result_html(client, CASES["MATCHED"])
    table = re.search(r"<table[^>]*data-evidence-table.*?</table>", html, re.S).group(0)
    for header in ("Số văn bản", "Nguồn", "Vị trí", "Phạm vi", "Điều kiện"):
        assert f">{header}</th>" in table
    assert A_ID in table and "Thu hồi theo lô" in table
    assert re.search(r'<a href="https?://[^"]+"[^>]*>Mở văn bản</a>', table)  # URL nguồn là link


def test_conditions_column_lists_only_values_present_in_the_record(client):
    html = result_html(client, {"product_name": CONDITIONAL_NAME, **CONFIRM})
    table = re.search(r"<table[^>]*data-evidence-table.*?</table>", html, re.S).group(0)
    assert "Thu hồi có điều kiện" in table
    row = {"recall_scope": "CONDITIONAL", "manufacture_date_norm": "2026-01-02", "package_size": "200g",
           "geographic_scope": "Hà Nội"}
    assert M.scope_conditions(row) == "NSX: 02/01/2026; Quy cách: 200g; Địa bàn: Hà Nội"
    assert M.scope_conditions({"recall_scope": "SPECIFIC_BATCH", "package_size": "200g"}) == ""


def test_all_batches_match_needs_user_actions_and_never_from_code(client):
    unconfirmed = result_html(client, {"product_name": ALL_BATCHES_NAME, **UNCONFIRMED})
    assert 'data-status="MATCHED"' not in unconfirmed
    no_scope_answer = result_html(client, {"product_name": ALL_BATCHES_NAME, **CONFIRM}, scope=None)
    assert 'data-status="UNCERTAIN"' in no_scope_answer and "data-scope-ask" in no_scope_answer
    answered = result_html(client, {"product_name": ALL_BATCHES_NAME, **CONFIRM})
    assert 'data-status="MATCHED"' in answered


def test_uncertain_has_reverify_and_manual_buttons_matched_does_not(client):
    uncertain = result_html(client, CASES["UNCERTAIN"])
    assert ">Xác minh lại</a>" in uncertain and ">Nhập tay</a>" in uncertain
    assert reverse("scanner:manual") in uncertain
    matched = result_html(client, CASES["MATCHED"])
    assert ">Xác minh lại</a>" not in matched and ">Nhập tay</a>" not in matched


def test_ocr_uncertain_reverify_goes_back_to_review_page(client):
    from test_scanner_flow import start_scan  # noqa: PLC0415 - helper dùng chung của test luồng

    rid = start_scan(client)
    client.post(reverse("scanner:verify", args=[rid]), {"product_name": A_NAME, "batch_number": A_LOT, **UNCONFIRMED})
    html = client.get(reverse("scanner:result", args=[rid])).content.decode()
    assert re.search(rf'href="{reverse("scanner:verify", args=[rid])}"[^>]*>Xác minh lại</a>', html)
    assert ">Chụp lại</a>" in html and ">Nhập tay</a>" in html


@pytest.mark.parametrize("code", ["INVALID_IMAGE", "OCR_FAILED", "ARTIFACTS_MISSING", "DATASET_EMPTY",
                                  "DATASET_INVALID", "DATASET_LOAD_FAILED"])
def test_error_page_has_code_and_no_decision_label(client, monkeypatch, code):
    def boom(*a, **k):
        raise EngineError(code, "chi tiết kỹ thuật không hiện cho người dùng")

    monkeypatch.setattr(engine_client, "decide", boom)
    resp = client.post(reverse("scanner:manual"), CASES["MATCHED"])
    html = resp.content.decode()
    assert resp.status_code == M.engine_error_display(code)[0]
    card = status_card(html)
    assert 'data-status="ERROR"' in card and "Lỗi kỹ thuật" in card and code in card
    assert "chi tiết kỹ thuật" not in html  # message kỹ thuật của engine không lộ ra người dùng
    for status in ("MATCHED", "NOT_MATCHED", "UNCERTAIN"):
        assert f'data-status="{status}"' not in html
    assert not any(label in html for label in LABELS.values())
    assert "Lý do:" not in html and "data-disclaimer" not in html
