"""Hợp đồng v0.8 (mục 4.8): xác nhận một bước gắn với giá trị đã xem; phạm vi hỏi ở trang kết quả cho đúng một hồ sơ.

Ngày viết: 11/12/2026. Engine mock (MOCK_DATASET, phiên bản "fixture-1"). Mỗi test ghi kịch bản trong docstring.
"""

import re

import pytest
from django.test import Client
from django.urls import reverse
from scanner_mock_data import (A_ID, A_LOT, A_NAME, ALL_BATCHES_ID, ALL_BATCHES_NAME, CONDITIONAL_NAME, CONFIRM,
                               REVIEW_LOT, REVIEW_NAME, UNCONFIRMED, answer_scope, review_id_of, stored_review)

from scanner import engine_client, services
from scanner import messages as P
from src.modeling.app_contract import EngineError

MATCH_INPUT = {"product_name": A_NAME, "batch_number": A_LOT}


def status_of(html: str) -> str:
    return re.search(r'class="rl-status [^"]*" data-status="(\w+)"', html).group(1)


def lookup(client, data):
    resp = client.post(reverse("scanner:manual"), data)
    assert resp.status_code == 302
    rid = review_id_of(resp)
    return rid, client.get(reverse("scanner:result", args=[rid])).content.decode()


def scope_post(client, rid, answer, record_id=A_ID, version=None):
    version = stored_review(client, rid)["data_version"] if version is None else version
    return client.post(reverse("scanner:scope", args=[rid]),
                       {"record_id": record_id, "dataset_version": version, "answer": answer})


# --------------------------------------------------------------------------- Xác nhận một bước


def test_confirm_records_name_and_lot_bound_to_values_and_never_scope(client, monkeypatch):
    """Bấm xác nhận -> cờ tên + lô kèm đúng giá trị đã xem; phạm vi KHÔNG được xác nhận."""
    seen = []
    real = engine_client.decide
    monkeypatch.setattr(engine_client, "decide", lambda f, c, conf, d, **kw: seen.append(dict(conf))
                        or real(f, c, conf, d, **kw))
    rid, html = lookup(client, {**MATCH_INPUT, **CONFIRM})
    assert seen[0] == {"identity_verified": True, "batch_verified": True, "scope_verified": False}
    assert stored_review(client, rid)["confirmations"] == {
        "identity_verified": True, "identity_value": A_NAME, "batch_verified": True, "batch_value": A_LOT}
    assert status_of(html) == "UNCERTAIN" and "VERIFY_NOTICE_SCOPE" in html  # còn chờ câu trả lời phạm vi


def test_changed_values_do_not_inherit_an_earlier_confirmation(client):
    """Đã xác nhận 0725 rồi đổi thành 0999 mà không xác nhận lại: lô không còn được coi là đã xác nhận."""
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    scan = services.Scan.from_dict(stored_review(client, rid))
    services.rematch(scan, {"product_name": A_NAME, "batch_number": "0999"}, scan.confirmations)
    assert scan.confirmations["identity_verified"] is True and scan.confirmations["batch_verified"] is False
    # Không thành «lô đã xác nhận không có trong dữ liệu» nhờ cờ cũ (tra cứu tay: NO_EXACT_RECORD như khi chưa xác nhận).
    assert scan.decision["reason"] != "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT"
    # Qua giao diện: gửi lại form không xác nhận thì cả hai cờ tắt.
    client.post(reverse("scanner:verify", args=[rid]), {"product_name": A_NAME, "batch_number": "0999", **UNCONFIRMED})
    assert stored_review(client, rid)["confirmations"]["batch_verified"] is False


def test_forged_confirmation_flags_in_post_are_ignored(client):
    """Cờ engine giả trong POST (identity_verified/scope_verified/scope) không có tác dụng."""
    rid, html = lookup(client, {**MATCH_INPUT, **UNCONFIRMED, "identity_verified": "True", "batch_verified": "1",
                                "scope_verified": "True", "scope": "APPLIES"})
    state = stored_review(client, rid)
    assert state["confirmations"]["identity_verified"] is False and "scope" not in state["confirmations"]
    assert status_of(html) != "MATCHED"


@pytest.mark.parametrize("lot", ["   ", "\t"])
def test_whitespace_only_value_is_never_confirmed(client, lot):
    rid, _ = lookup(client, {"product_name": A_NAME, "batch_number": lot, **CONFIRM})
    conf = stored_review(client, rid)["confirmations"]
    assert conf["batch_verified"] is False and conf["batch_value"] == "" and conf["identity_verified"] is True


def test_ocr_value_that_is_not_available_cannot_be_confirmed_unchanged():
    """Giá trị OCR không ở trạng thái AVAILABLE (mơ hồ, gợi ý) không được xác nhận nếu người dùng chưa gõ/chọn lại."""
    from scanner.forms import VerificationForm  # noqa: PLC0415

    ocr = {"product_name": {"value": A_NAME, "state": "SUGGESTED"}, "batch_number": {"value": A_LOT,
                                                                                       "state": "AVAILABLE"}}
    form = VerificationForm({**MATCH_INPUT, **CONFIRM}, ocr_fields=ocr)
    assert form.is_valid(), form.errors
    conf = form.confirmations()
    assert conf["identity_verified"] is False and conf["batch_verified"] is True
    edited = VerificationForm({"product_name": A_NAME + " 500 g", "batch_number": A_LOT, **CONFIRM}, ocr_fields=ocr)
    assert edited.is_valid() and edited.confirmations()["identity_verified"] is True


def test_templates_have_no_unclosed_multiline_comment():
    """{# ... #} chỉ được trên một dòng trong Django; chú thích nhiều dòng sẽ lộ ra trang."""
    from pathlib import Path  # noqa: PLC0415

    root = Path(__file__).resolve().parents[2] / "app"
    bad = [f"{t.relative_to(root)}:{n}" for t in root.rglob("templates/**/*.html")
           for n, line in enumerate(t.read_text(encoding="utf-8").splitlines(), 1) if "{#" in line and "#}" not in line]
    assert bad == []


# --------------------------------------------------------------------------- Câu hỏi phạm vi


def test_scope_question_shows_the_record_conditions_and_source_before_asking(client):
    """Khớp tên + lô: hiện hồ sơ, điều kiện có trong hồ sơ, link nguồn, rồi mới hỏi 3 lựa chọn."""
    _, html = lookup(client, {**MATCH_INPUT, **CONFIRM})
    section = re.search(r'<section class="rl-card rl-scope".*?</section>', html, re.S).group(0)
    assert f'data-scope-ask="{A_ID}"' in section
    assert "CÔNG TY MẪU" in section and "Toàn quốc (mẫu)" in section and "500 g" in section
    assert 'href="https://example.invalid/vb-mẫu-001"' in section
    for label in ("Phù hợp", "Không phù hợp", "Chưa xác định"):
        assert f">{label}</button>" in section
    assert 'name="csrfmiddlewaretoken"' in section and 'method="post"' in section


def test_scope_question_never_invents_conditions():
    """Hồ sơ không nêu điều kiện nào: không có câu hỏi (không hỏi chung chung), không tự thêm điều kiện."""
    q = P.scope_question({"responsible_company": "", "geographic_scope": "", "manufacturer": "", "package_size": ""})
    assert q == {"conditions": [], "question": ""}
    q = P.scope_question({"responsible_company": "CTY X", "geographic_scope": ""})
    assert q["conditions"] == [("Đơn vị chịu trách nhiệm/nhập khẩu", "CTY X")] and "Địa bàn" not in q["question"]


def test_positive_answer_reruns_rules_and_matches(client):
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    resp = scope_post(client, rid, "APPLIES")
    assert resp.status_code == 302
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "MATCHED" and "EXACT_IDENTITY_BATCH_SCOPE" in html
    assert stored_review(client, rid)["confirmations"]["scope"] == {
        "record_id": A_ID, "dataset_version": "fixture-1", "answer": "APPLIES"}
    assert "data-scope-ask" not in html  # đã kết luận: không hỏi nữa


@pytest.mark.parametrize("answer,reason", [("NOT_APPLICABLE", "SCOPE_NOT_APPLICABLE"),
                                           ("UNKNOWN", "SCOPE_UNDETERMINED")])
def test_negative_or_unknown_answer_stays_uncertain_never_not_matched(client, answer, reason):
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    html = client.get(scope_post(client, rid, answer)["Location"]).content.decode()
    assert status_of(html) == "UNCERTAIN" and reason in html
    assert 'data-status="NOT_MATCHED"' not in html
    # Câu hỏi vẫn hiện để người dùng đổi câu trả lời sau khi đọc nguồn; lựa chọn hiện tại được đánh dấu.
    assert f'data-scope-answer="{answer}"' in html and 'aria-pressed="true"' in html


def test_positive_answer_cannot_override_ocr_identity_requirement(client):
    """OCR chưa xác nhận tên + lô: kết quả không hỏi phạm vi; POST «Phù hợp» giả bị từ chối, không MATCHED."""
    from test_scanner_flow import start_scan  # noqa: PLC0415

    rid = start_scan(client)
    client.post(reverse("scanner:verify", args=[rid]), {**MATCH_INPUT, **UNCONFIRMED})
    assert stored_review(client, rid)["decision"]["reason"] == "VERIFY_OCR_IDENTITY_AND_BATCH"
    resp = scope_post(client, rid, "APPLIES")
    assert resp.status_code == 400 and "không còn khớp" in resp.content.decode()
    assert stored_review(client, rid)["decision"]["status"] == "UNCERTAIN"


@pytest.mark.parametrize("record_id,version", [(ALL_BATCHES_ID, None), (A_ID, "fixture-0")])
def test_answer_for_another_record_or_dataset_version_is_rejected(client, record_id, version):
    """Câu trả lời chỉ gắn với hồ sơ đang hiện và phiên bản dữ liệu hiện tại."""
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    resp = scope_post(client, rid, "APPLIES", record_id=record_id, version=version)
    assert resp.status_code == 400 and 'data-scope-error' in resp.content.decode()
    assert stored_review(client, rid)["decision"]["reason"] == "VERIFY_NOTICE_SCOPE"
    assert "scope" not in stored_review(client, rid)["confirmations"]


def test_invalid_answer_and_get_are_rejected(client):
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    assert scope_post(client, rid, "YES").status_code == 400
    assert client.get(reverse("scanner:scope", args=[rid])).status_code == 405
    assert stored_review(client, rid)["decision"]["reason"] == "VERIFY_NOTICE_SCOPE"


def test_scope_post_needs_csrf(client):
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.cookies = client.cookies
    resp = csrf_client.post(reverse("scanner:scope", args=[rid]),
                            {"record_id": A_ID, "dataset_version": "fixture-1", "answer": "APPLIES"})
    assert resp.status_code == 403
    assert stored_review(client, rid)["decision"]["status"] == "UNCERTAIN"


def test_scope_answer_is_dropped_when_values_are_edited(client):
    """Đã MATCHED rồi sửa lô: câu trả lời phạm vi cũ không đi theo (form xác minh không mang phạm vi)."""
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    scope_post(client, rid, "APPLIES")
    client.post(reverse("scanner:verify", args=[rid]), {**MATCH_INPUT, **CONFIRM})
    state = stored_review(client, rid)
    assert "scope" not in state["confirmations"] and state["decision"]["reason"] == "VERIFY_NOTICE_SCOPE"


def test_stale_scope_answer_after_dataset_change_is_not_reused(client, monkeypatch):
    """Dữ liệu đổi phiên bản trước lần đối chiếu lại: engine bỏ câu trả lời cũ và hỏi lại."""
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    scope_post(client, rid, "APPLIES")
    real_load = engine_client.load_dataset
    monkeypatch.setattr(engine_client, "load_dataset", lambda: {**real_load(), "version": "fixture-2"})
    real_decide = engine_client.decide

    def decide(fields, corrections, confirmations, dataset, *, input_source="OCR"):
        from src.modeling import app_api  # engine thật trên dữ liệu mock (mock luôn dùng phiên bản của nó)
        return app_api.decide(fields, corrections, confirmations, dataset, input_source=input_source)

    monkeypatch.setattr(engine_client, "decide", decide)
    scan = services.Scan.from_dict(stored_review(client, rid))
    services.rematch(scan, scan.corrections, scan.confirmations)
    assert scan.decision["reason"] == "VERIFY_NOTICE_SCOPE" and scan.data_version == "fixture-2"
    monkeypatch.setattr(engine_client, "decide", real_decide)


def test_technical_failure_on_scope_rerun_is_error_page_not_a_decision(client, monkeypatch):
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})

    def boom(*a, **k):
        raise EngineError("DATASET_LOAD_FAILED", "chi tiết")

    monkeypatch.setattr(engine_client, "decide", boom)
    resp = scope_post(client, rid, "APPLIES")
    html = resp.content.decode()
    assert resp.status_code == P.engine_error_display("DATASET_LOAD_FAILED")[0]
    assert 'data-status="ERROR"' in html
    for status in ("MATCHED", "NOT_MATCHED", "UNCERTAIN"):
        assert f'data-status="{status}"' not in html
    assert stored_review(client, rid)["decision"]["reason"] == "VERIFY_NOTICE_SCOPE"  # không ghi câu trả lời


# --------------------------------------------------------------------------- Không cần phạm vi để báo «chưa thấy»


def test_verified_absent_lot_needs_no_scope_question(client):
    """Tên đã xác nhận có trong dữ liệu, lô khác hẳn và không có lô gần giống: NOT_MATCHED, không hỏi phạm vi."""
    _, html = lookup(client, {"product_name": A_NAME, "batch_number": "9999", **CONFIRM})
    assert status_of(html) == "NOT_MATCHED" and "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT" in html
    assert "data-scope-ask" not in html and "Hồ sơ gần giống" not in html


@pytest.mark.parametrize("data,reason", [
    ({"product_name": REVIEW_NAME, "batch_number": REVIEW_LOT}, "SOURCE_REVIEW_REQUIRED"),
    ({"product_name": CONDITIONAL_NAME}, "CONDITIONAL_SCOPE_REVIEW"),
])
def test_review_and_conditional_records_are_never_asked_or_matched(client, data, reason):
    _, html = lookup(client, {**data, **CONFIRM})
    assert status_of(html) == "UNCERTAIN" and reason in html and "data-scope-ask" not in html


def test_all_batches_record_asks_scope_then_matches(client):
    rid, html = lookup(client, {"product_name": ALL_BATCHES_NAME, **CONFIRM})
    assert f'data-scope-ask="{ALL_BATCHES_ID}"' in html
    html = client.get(scope_post(client, rid, "APPLIES", record_id=ALL_BATCHES_ID)["Location"]).content.decode()
    assert status_of(html) == "MATCHED" and "ALL_BATCHES_SCOPE_VERIFIED" in html


def test_manual_lookup_has_no_ocr_pretence(client):
    """Tra cứu thủ công: input_source MANUAL, không ảnh, không chữ «Chưa rõ» của OCR, không gọi OCR."""
    rid, html = lookup(client, {**MATCH_INPUT, **CONFIRM})
    assert stored_review(client, rid)["decision"]["input_source"] == "MANUAL"
    assert stored_review(client, rid)["ocr_runs"] == 0 and "has-photo" not in html
    assert answer_scope(client, rid).status_code == 302


# --------------------------------------------------------------------------- Ràng buộc phạm vi phía server (rà soát 11/12)


def _wrap_decide(monkeypatch, change):
    real = engine_client.decide

    def fake(f, c, conf, d, **kw):
        out = real(f, c, conf, d, **kw)
        change(out)
        return out
    monkeypatch.setattr(engine_client, "decide", fake)


def test_record_without_conditions_is_not_asked_and_cannot_be_answered(client, monkeypatch):
    """Hồ sơ cần phạm vi nhưng không nêu đơn vị/nhà sản xuất/địa bàn/quy cách: không hiện câu hỏi chung chung,
    hiện nguồn và giữ UNCERTAIN; POST trả lời (kể cả giả mạo đúng record_id) bị từ chối 400."""
    def blank(out):
        for r in out.get("evidence") or []:
            r.update(responsible_company="", manufacturer="", geographic_scope="", package_size="")
    _wrap_decide(monkeypatch, blank)
    rid, html = lookup(client, {**MATCH_INPUT, **CONFIRM})
    assert status_of(html) == "UNCERTAIN" and "data-scope-ask" not in html
    section = re.search(r'<section class="rl-card rl-scope"[^>]*data-scope-missing="([^"]+)".*?</section>', html, re.S)
    assert section and section.group(1) == A_ID and 'href="https://example.invalid/vb-mẫu-001"' in section.group(0)
    assert "có phù hợp không" not in html
    resp = scope_post(client, rid, "APPLIES")
    assert resp.status_code == 400 and stored_review(client, rid)["decision"]["status"] == "UNCERTAIN"


def test_multiple_records_are_never_asked_and_answers_are_rejected(client, monkeypatch):
    """Hai hồ sơ cùng khớp (MULTIPLE_EXACT_RECORDS): không hỏi phạm vi; POST cho một trong hai bị từ chối."""
    def two(out):
        if out.get("evidence"):
            out["evidence"] = [out["evidence"][0], dict(out["evidence"][0], record_id="VN-B-MAU-001-B")]
            out.update(status="UNCERTAIN", reason="MULTIPLE_EXACT_RECORDS")
    _wrap_decide(monkeypatch, two)
    rid, html = lookup(client, {**MATCH_INPUT, **CONFIRM})
    assert "data-scope-ask" not in html and "data-scope-missing" not in html
    for record_id in (A_ID, "VN-B-MAU-001-B"):
        assert scope_post(client, rid, "APPLIES", record_id=record_id).status_code == 400
    assert stored_review(client, rid)["decision"]["reason"] == "MULTIPLE_EXACT_RECORDS"


def test_scope_answer_from_another_session_is_not_found(client):
    """Phiên khác (trình duyệt/thiết bị khác) gửi câu trả lời cho review_id của phiên này: 404, không đổi gì."""
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    version = stored_review(client, rid)["data_version"]
    other = Client()
    resp = other.post(reverse("scanner:scope", args=[rid]),
                      {"record_id": A_ID, "dataset_version": version, "answer": "APPLIES"})
    assert resp.status_code == 404
    assert stored_review(client, rid)["decision"]["reason"] == "VERIFY_NOTICE_SCOPE"
    assert "scope" not in stored_review(client, rid)["confirmations"]


def test_two_tabs_keep_separate_scope_answers(client):
    """Hai lượt tra cứu trong hai tab (cùng phiên): trả lời ở tab 1 không áp dụng sang tab 2; câu trả lời
    của tab 1 gửi vào tab 2 (hồ sơ khác) bị từ chối."""
    rid1, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    rid2, _ = lookup(client, {"product_name": ALL_BATCHES_NAME, **CONFIRM})
    assert scope_post(client, rid1, "APPLIES").status_code == 302
    assert stored_review(client, rid1)["decision"]["status"] == "MATCHED"
    tab2 = stored_review(client, rid2)
    assert tab2["decision"]["reason"] == "VERIFY_NOTICE_SCOPE" and "scope" not in tab2["confirmations"]
    assert scope_post(client, rid2, "APPLIES", record_id=A_ID).status_code == 400  # hồ sơ của tab 1
    assert stored_review(client, rid2)["decision"]["status"] == "UNCERTAIN"


def test_same_answer_posted_twice_is_idempotent(client):
    """Gửi lại cùng câu trả lời (bấm hai lần / tải lại): cùng kết quả, không lỗi."""
    rid, _ = lookup(client, {**MATCH_INPUT, **CONFIRM})
    assert scope_post(client, rid, "NOT_APPLICABLE").status_code == 302
    first = stored_review(client, rid)["decision"]
    assert scope_post(client, rid, "NOT_APPLICABLE").status_code == 302
    second = stored_review(client, rid)["decision"]
    assert (first["status"], first["reason"]) == (second["status"], second["reason"]) == (
        "UNCERTAIN", "SCOPE_NOT_APPLICABLE")


@pytest.mark.parametrize("data,reason,source", [
    ({"product_name": REVIEW_NAME, "batch_number": REVIEW_LOT}, "SOURCE_REVIEW_REQUIRED", "vb-mẫu-901"),
    ({"product_name": CONDITIONAL_NAME}, "CONDITIONAL_SCOPE_REVIEW", "vb-mẫu-102"),
])
def test_review_and_conditional_results_still_show_source_and_reason(client, data, reason, source):
    """Hồ sơ review / có điều kiện: không hỏi phạm vi, không MATCHED, nhưng vẫn hiện lý do và link văn bản nguồn."""
    _, html = lookup(client, {**data, **CONFIRM})
    assert status_of(html) == "UNCERTAIN" and reason in html
    assert f'href="https://example.invalid/{source}"' in html
