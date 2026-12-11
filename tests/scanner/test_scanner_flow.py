"""Luồng review -> kết quả: không OCR lại, xác nhận chỉ bằng nút bấm (v0.8), cờ chỉ do người dùng, thông điệp luôn có."""

import importlib
import io
import re

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from scanner_mock_data import (A_ID, A_LOT, A_NAME, ALL_BATCHES_ID, ALL_BATCHES_NAME, CONDITIONAL_NAME, CONFIRM,
                               REVIEW_ID, REVIEW_LOT, REVIEW_NAME, UNCONFIRMED, assert_not_preconfirmed,
                               review_id_of, stored_review, submit)

from scanner import engine_client
from scanner import messages as P
from src.modeling.app_contract import EngineError



def png():
    buf = io.BytesIO()
    Image.new("RGB", (40, 30)).save(buf, "PNG")
    return SimpleUploadedFile("a.png", buf.getvalue(), content_type="image/png")


def start_scan(client) -> str:
    resp = client.post(reverse("scanner:upload"), {"images": [png()]})
    assert resp.status_code == 302
    return re.search(r"/scan/(?:review|result)/([0-9a-f]{32})/", resp["Location"]).group(1)


def status_of(html: str) -> str:
    return re.search(r'class="rl-status [^"]*" data-status="(\w+)"', html).group(1)


VERIFY_ALL = {"product_name": A_NAME, "batch_number": A_LOT, **CONFIRM}


def test_one_unticked_confirm_checkbox_and_one_submit_button_on_review_and_manual(client):
    """Giao diện 11/12: ô tick «Xác nhận thông tin» (không tick sẵn) + nút «Đối chiếu» không mang giá trị action."""
    rid = start_scan(client)
    for url in (reverse("scanner:verify", args=[rid]), reverse("scanner:manual")):
        html = client.get(url).content.decode()
        assert_not_preconfirmed(html)
        assert 'name="confirm_' not in html and "Thông tin chưa rõ — sửa hoặc chụp lại" not in html, url
        assert ">Xác nhận thông tin</label>" in html
        assert "Kiểm tra tên sản phẩm và từng ký tự của mã lô với bao bì trước khi tiếp tục." in html
        submit_btn = re.search(r'<button type="submit" form="rl-(?:verify|manual)-form"[^>]*data-action-submit>.*?</button>',
                               html, re.S)
        assert submit_btn and "Đối chiếu" in submit_btn.group(0) and "name=" not in submit_btn.group(0), url
        # Enter / "Go" không gửi form: nút gửi đầu tiên của form bị vô hiệu hóa.
        blocker = re.search(r'<button type="submit" disabled hidden[^>]*data-block-implicit-submit>', html)
        assert blocker and 'name="action"' not in blocker.group(0)


def test_checkbox_post_values_map_to_confirm_or_unconfirmed(client):
    """Không tick: chỉ ô ẩn "unconfirmed" được gửi. Tick: gửi cả hai, giá trị sau cùng "confirm" được dùng."""
    rid = start_scan(client)
    base = {"product_name": A_NAME, "batch_number": A_LOT}
    client.post(reverse("scanner:verify", args=[rid]), {**base, "action": "unconfirmed"})
    assert stored_review(client, rid)["confirmations"]["batch_verified"] is False
    client.post(reverse("scanner:verify", args=[rid]), {**base, "action": ["unconfirmed", "confirm"]})
    conf = stored_review(client, rid)["confirmations"]
    assert conf["identity_verified"] is True and conf["batch_verified"] is True and "scope" not in conf


def test_nothing_preconfirmed_when_returning_to_edit(client):
    rid = start_scan(client)
    client.post(reverse("scanner:verify", args=[rid]), VERIFY_ALL)
    html = client.get(reverse("scanner:verify", args=[rid])).content.decode()
    assert_not_preconfirmed(html)


def test_missing_or_forged_action_is_rejected(client):
    rid = start_scan(client)
    for data in ({"product_name": A_NAME, "batch_number": A_LOT},
                 {"product_name": A_NAME, "batch_number": A_LOT, "action": "confirm_all"},
                 {"product_name": A_NAME, "batch_number": A_LOT, "confirm_scope": "on", "scope_verified": "True"}):
        assert client.post(reverse("scanner:verify", args=[rid]), data).status_code == 400
        assert client.post(reverse("scanner:manual"), data).status_code == 400
    assert stored_review(client, rid)["decision"] is None


def test_result_before_review_is_submitted_goes_back_to_review(client):
    rid = start_scan(client)
    resp = client.get(reverse("scanner:result", args=[rid]))
    assert resp.status_code == 302 and resp["Location"] == reverse("scanner:verify", args=[rid])


def test_review_resubmit_rematches_without_running_ocr_again(client, fake_engine):
    rid = start_scan(client)
    assert fake_engine.calls == 1

    resp = submit(client, reverse("scanner:verify", args=[rid]), VERIFY_ALL, scope="APPLIES")
    assert resp.status_code == 302 and resp["Location"].endswith(f"/scan/result/{rid}/")
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "MATCHED"
    assert A_ID in html and "Mở văn bản</a>" in html
    assert "Hồ sơ gần giống" not in html  # ứng viên chỉ hiện khi UNCERTAIN

    resp = client.post(reverse("scanner:verify", args=[rid]), {**VERIFY_ALL, "batch_number": "0999"})
    assert resp.status_code == 302
    assert status_of(client.get(resp["Location"]).content.decode()) == "NOT_MATCHED"
    assert fake_engine.calls == 1  # chỉ đối sánh lại
    state = stored_review(client, rid)
    assert state["ocr_runs"] == 1 and state["match_runs"] == 3  # xác nhận, trả lời phạm vi, sửa lô
    assert state["corrections"]["batch_number"] == "0999"


def test_flags_come_only_from_the_confirm_button(client, monkeypatch):
    """Cờ không đặt True trong code: «chưa xác nhận» -> cờ False; nút xác nhận -> tên + lô, KHÔNG phạm vi."""
    seen = []
    real_decide = engine_client.decide

    def spy(fields, corrections, confirmations, dataset, *, input_source="OCR"):
        seen.append((dict(confirmations), input_source))
        return real_decide(fields, corrections, confirmations, dataset, input_source=input_source)

    monkeypatch.setattr(engine_client, "decide", spy)
    rid = start_scan(client)
    client.post(reverse("scanner:verify", args=[rid]), {"product_name": A_NAME, "batch_number": A_LOT, **UNCONFIRMED})
    client.post(reverse("scanner:verify", args=[rid]), VERIFY_ALL)
    assert seen[0][0] == {"identity_verified": False, "batch_verified": False, "scope_verified": False}
    assert seen[1][0] == {"identity_verified": True, "batch_verified": True, "scope_verified": False}
    assert {src for _, src in seen} == {"OCR"}


def test_ocr_values_without_confirmation_are_not_matched(client):
    rid = start_scan(client)
    client.post(reverse("scanner:verify", args=[rid]), {"product_name": A_NAME, "batch_number": A_LOT, **UNCONFIRMED})
    html = client.get(reverse("scanner:result", args=[rid])).content.decode()
    assert status_of(html) == "UNCERTAIN"
    assert "VERIFY_OCR_IDENTITY_AND_BATCH" in html


def test_edited_value_without_confirming_is_allowed_but_never_matched(client):
    rid = start_scan(client)
    resp = client.post(reverse("scanner:verify", args=[rid]), {"product_name": A_NAME, "batch_number": "0001",
                                                               **UNCONFIRMED})
    assert resp.status_code == 302  # sửa một ô không phải là xác nhận
    assert status_of(client.get(resp["Location"]).content.decode()) == "UNCERTAIN"
    assert stored_review(client, rid)["confirmations"] == {
        "identity_verified": False, "identity_value": "", "batch_verified": False, "batch_value": ""}


def test_confirm_never_verifies_an_empty_field(client, monkeypatch):
    """Không gán hàng loạt: bấm xác nhận khi ô số lô trống chỉ xác nhận tên."""
    seen = []
    real_decide = engine_client.decide
    monkeypatch.setattr(engine_client, "decide", lambda f, c, conf, d, **kw: seen.append(dict(conf))
                        or real_decide(f, c, conf, d, **kw))
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, **CONFIRM})
    assert resp.status_code == 302
    assert seen[0]["identity_verified"] is True and seen[0]["batch_verified"] is False
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "UNCERTAIN" and "MISSING_BATCH" in html


@pytest.mark.parametrize("data,expected", [
    (VERIFY_ALL, "MATCHED"),
    ({**VERIFY_ALL, "batch_number": "0999"}, "NOT_MATCHED"),
    ({"product_name": A_NAME, **CONFIRM}, "UNCERTAIN"),
])
def test_manual_lookup_three_statuses_with_disclaimer(client, data, expected):
    resp = submit(client, reverse("scanner:manual"), data, scope="APPLIES")
    assert resp.status_code == 302
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == expected
    card = re.search(r'<section class="rl-status.*?</section>', html, re.S).group(0)
    if expected == "NOT_MATCHED":  # một câu chính = lý do cụ thể, không lặp nhãn/khuyến nghị
        assert P.status_display(expected).headline not in card and P.status_display(expected).advice not in card
    else:
        assert P.status_display(expected).headline in card
    assert P.disclaimer("fixture-1") in card  # thông điệp bắt buộc kèm phiên bản dữ liệu thật của engine
    assert html.count(P.disclaimer("fixture-1")) == 1  # chỉ trong thẻ kết quả; bản demo bỏ footer


def test_manual_lookup_uses_manual_input_source(client):
    resp = client.post(reverse("scanner:manual"), VERIFY_ALL)
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    assert stored_review(client, rid)["decision"]["input_source"] == "MANUAL"


def test_not_matched_never_says_safe(client):
    resp = client.post(reverse("scanner:manual"), {**VERIFY_ALL, "batch_number": "0999"})
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "NOT_MATCHED"
    without_disclaimer = html.replace(P.disclaimer("fixture-1"), "")
    assert "an toàn" not in without_disclaimer.lower()


@pytest.mark.parametrize("action", [UNCONFIRMED, CONFIRM])
def test_near_lot_is_uncertain_with_candidate_confirmed_or_not(client, action):
    # v0.8 (mục 4.8): xác nhận nghĩa là «đây là ký tự tôi đọc được», không bỏ qua hồ sơ gần giống. Không đổi O/0.
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "batch_number": "O725", **action})
    html = client.get(resp["Location"]).content.decode()
    assert status_of(html) == "UNCERTAIN"
    assert "NEAR_CANDIDATES_VERIFY" in html and "data-fields-to-check" in html
    assert "Hồ sơ gần giống" in html and A_ID in html  # cùng tên, lô lệch một ký tự
    assert stored_review(client, review_id_of(resp))["corrections"]["batch_number"] == "O725"


@pytest.mark.parametrize("data,status,reason,record", [
    ({"product_name": REVIEW_NAME, "batch_number": REVIEW_LOT, **CONFIRM}, "UNCERTAIN", "SOURCE_REVIEW_REQUIRED",
     REVIEW_ID),
    ({"product_name": ALL_BATCHES_NAME, **CONFIRM}, "MATCHED", "ALL_BATCHES_SCOPE_VERIFIED", ALL_BATCHES_ID),
    ({"product_name": CONDITIONAL_NAME, **CONFIRM}, "UNCERTAIN", "CONDITIONAL_SCOPE_REVIEW", "VN-S-MAU-002"),
])
def test_review_all_batches_and_conditional_records(client, data, status, reason, record):
    # Hồ sơ review và hồ sơ có điều kiện không bao giờ hỏi phạm vi, nên «Phù hợp» không thể đẩy chúng lên MATCHED.
    html = client.get(submit(client, reverse("scanner:manual"), data, scope="APPLIES")["Location"]).content.decode()
    assert status_of(html) == status and reason in html and record in html


@pytest.mark.parametrize("code", ["ARTIFACTS_MISSING", "OCR_FAILED", "DATASET_EMPTY", "DATASET_INVALID",
                                  "DATASET_LOAD_FAILED"])
def test_engine_error_in_decide_is_error_page_not_not_matched(client, monkeypatch, code):
    def boom(*a, **k):
        raise EngineError(code, "chi tiết kỹ thuật")

    monkeypatch.setattr(engine_client, "decide", boom)
    resp = client.post(reverse("scanner:manual"), VERIFY_ALL)
    html = resp.content.decode()
    assert resp.status_code == P.engine_error_display(code)[0]
    assert 'data-status="ERROR"' in html
    for label in ("Khớp hồ sơ thu hồi", "Chưa thấy trong dữ liệu đã thu thập", "Cần xác minh"):
        assert label not in html


def test_empty_database_dataset_is_dataset_empty_error(client, settings, monkeypatch):
    settings.RECALLLENS_ENGINE = "real"  # mock luôn dùng dữ liệu mẫu (KI-05); dùng engine mock làm "engine thật"
    settings.RECALLLENS_DATASET = "db"  # DB test rỗng: không có hồ sơ nào
    monkeypatch.setattr(engine_client, "_engine", lambda: importlib.import_module(engine_client.MOCK_MODULE))
    resp = client.post(reverse("scanner:manual"), VERIFY_ALL)
    assert resp.status_code == 503 and 'data-status="ERROR"' in resp.content.decode()
    assert "Chưa tìm thấy" not in resp.content.decode()


def test_unknown_or_expired_review_returns_404(client):
    assert client.get(reverse("scanner:result", args=["0" * 32])).status_code == 404
    assert client.get(reverse("scanner:verify", args=["0" * 32])).status_code == 404


def test_review_state_has_no_image_bytes_and_preview_is_a_small_jpeg_file(client, settings):
    rid = start_scan(client)
    state = stored_review(client, rid)
    assert len(state["images"]) == 1
    assert not any(isinstance(v, (bytes, bytearray)) for v in state.values())
    preview = settings.RECALLLENS_TMP_DIR / rid / state["images"][0]["preview"]
    assert preview.read_bytes()[:2] == b"\xff\xd8"
