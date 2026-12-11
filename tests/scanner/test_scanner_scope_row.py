"""Dòng «Phạm vi» trong bảng «So sánh nhanh thông tin» (v0.8): bảng không được trông «khớp hết» khi phạm vi chưa xác nhận.

Ngày viết: 11/12/2026. Engine mock (MOCK_DATASET, phiên bản "fixture-1"). Kịch bản từng test ghi ở docstring.
"""

import re

import pytest
from django.urls import reverse
from scanner_mock_data import A_ID, A_LOT, A_NAME, CONFIRM, answer_scope, review_id_of

from scanner import services, views
from scanner import messages as P


def lookup(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "batch_number": A_LOT, **CONFIRM})
    assert resp.status_code == 302
    rid = review_id_of(resp)
    return rid, client.get(reverse("scanner:result", args=[rid])).content.decode()


def scope_row(html: str) -> str:
    table = re.search(r"data-comparison-table.*?</table>", html, re.S)
    assert table, "trang kết quả phải có bảng so sánh"
    row = re.search(r"<tr[^>]*>(?:(?!</tr>).)*Phạm vi(?:(?!</tr>).)*</tr>", table.group(0), re.S)
    assert row, "bảng so sánh phải có dòng Phạm vi"
    return row.group(0)


def test_scope_row_pending_before_the_scope_answer(client):
    """Xác nhận tên + lô, chưa trả lời phạm vi: dòng Phạm vi «Chưa xác nhận» (không «Khớp»), có phạm vi của hồ sơ
    và liên kết tới câu hỏi phạm vi; kết quả vẫn UNCERTAIN."""
    _, html = lookup(client)
    row = scope_row(html)
    assert 'data-scope-row="scope_pending"' in row and "Chưa xác nhận" in row and "Khớp" not in row
    assert any(label in row for label in P.SCOPE_LABELS.values())
    assert 'href="#rl-scope"' in row and 'id="rl-scope"' in html
    assert 'data-status="UNCERTAIN"' in html


@pytest.mark.parametrize("answer", ["APPLIES", "NOT_APPLICABLE", "UNKNOWN"])
def test_scope_row_shows_the_answer_given_for_this_record(client, answer):
    """Trả lời phạm vi cho hồ sơ đang so -> dòng Phạm vi hiện đúng nhãn câu trả lời, không còn «Chưa xác nhận»."""
    rid, _ = lookup(client)
    assert answer_scope(client, rid, answer).status_code == 302
    row = scope_row(client.get(reverse("scanner:result", args=[rid])).content.decode())
    assert P.SCOPE_ANSWER_LABELS[answer] in row and "Chưa xác nhận" not in row
    assert 'href="#rl-scope"' not in row


def _scan_with_answer(record_id: str, dataset_version: str) -> services.Scan:
    scan = services.Scan(id="x" * 32, origin="manual", ocr_lines=[], fields=services.empty_fields(),
                         created_at=0, updated_at=0)
    scan.data_version = "fixture-1"
    scan.confirmations = {"scope": {"record_id": record_id, "dataset_version": dataset_version, "answer": "APPLIES"}}
    return scan


@pytest.mark.parametrize("record_id, version", [("VN-B-KHAC-999", "fixture-1"), (A_ID, "fixture-0")])
def test_scope_row_ignores_an_answer_bound_to_another_record_or_version(record_id, version):
    """«Phù hợp» cho hồ sơ khác hoặc phiên bản dữ liệu khác không được hiện là đã xác nhận cho hồ sơ đang so."""
    ref = {"record_id": A_ID, "scope_label": "Thu hồi theo lô", "conditions": "Địa bàn: Toàn quốc"}
    row = views._scope_comparison_row(_scan_with_answer(record_id, version), ref)
    assert row["match_state"] == "scope_pending" and row["package_val"] == "Chưa xác nhận"
    assert row["record_val"] == "Thu hồi theo lô – Địa bàn: Toàn quốc"
