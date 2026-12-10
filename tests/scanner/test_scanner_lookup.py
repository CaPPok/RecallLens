"""T4.05: trang chủ, tra cứu thủ công (/lookup/, TC05) và danh mục qua engine_client (engine mock)."""

import re

import pytest
from django.test import Client
from django.urls import reverse
from scanner_mock_data import A_ID, A_LOT, A_NAME, stored_review

from scanner import engine_client, services
from scanner import messages as M
from src.modeling.app_contract import EngineError

TICKS = {"confirm_product_name": "on", "confirm_batch_number": "on", "confirm_scope": "on"}
MANUAL = {"product_name": A_NAME, "batch_number": A_LOT, **TICKS}


def test_lookup_route_is_lookup_and_post_needs_csrf():
    assert reverse("scanner:manual") == "/lookup/"
    assert Client(enforce_csrf_checks=True).post("/lookup/", MANUAL).status_code == 403


def test_tc05_manual_lookup_and_edits_never_run_ocr(client, fake_engine):
    resp = client.post(reverse("scanner:manual"), MANUAL)
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    assert stored_review(client, rid)["decision"]["input_source"] == "MANUAL"

    # sửa trường rồi đối chiếu lại trên review của tra cứu tay
    resp = client.post(reverse("scanner:verify", args=[rid]), {**MANUAL, "batch_number": "0999"})
    assert resp.status_code == 302
    html = client.get(resp["Location"]).content.decode()
    assert 'data-status="NOT_MATCHED"' in html
    assert stored_review(client, rid)["decision"]["input_source"] == "MANUAL"
    assert fake_engine.calls == 0  # không lần nào gọi extract_images
    assert stored_review(client, rid)["ocr_runs"] == 0


def test_manual_lookup_without_ticks_is_never_matched(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "batch_number": A_LOT})
    html = client.get(resp["Location"]).content.decode()
    assert 'data-status="MATCHED"' not in html and 'data-status="UNCERTAIN"' in html


def test_manual_lookup_keeps_lot_as_string_with_leading_zeros(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": "BÁNH QUY MẪU B", "batch_number": "0001", **TICKS})
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    stored = stored_review(client, rid)
    assert stored["corrections"]["batch_number"] == "0001" and isinstance(stored["corrections"]["batch_number"], str)
    assert 'data-status="MATCHED"' in client.get(resp["Location"]).content.decode()


def test_home_has_three_steps_and_stats_from_dataset(client):
    html = client.get(reverse("scanner:home")).content.decode()
    for step in ("1. Mặt trước", "2. Số lô, NSX, HSD", "3. Giữ máy thẳng, đủ sáng"):
        assert step in html
    ds = engine_client.load_dataset()
    assert f"<dd>{len(ds['clean']) + len(ds['review'])}</dd>" in html  # số dòng lấy từ dataset, không hardcode
    assert f"<dd>{M.format_date(M.data_label(ds['version']))}</dd>" in html  # snapshot / phiên bản thật
    assert "CƠ QUAN MẪU" in html  # nguồn công bố


def test_catalog_reads_through_engine_client_and_lists_mock_records(client, monkeypatch):
    calls = []
    real = engine_client.load_dataset
    monkeypatch.setattr(engine_client, "load_dataset", lambda: calls.append(1) or real())
    services.reset_caches()
    html = client.get(reverse("scanner:recall_list")).content.decode()
    assert calls and A_ID in html
    detail = client.get(reverse("scanner:recall_detail", args=[A_ID])).content.decode()
    assert A_NAME in detail and "Mở văn bản nguồn" in detail


@pytest.mark.parametrize("url_name,args", [("scanner:home", []), ("scanner:recall_list", []),
                                           ("scanner:recall_detail", [A_ID])])
def test_dataset_error_shows_error_card_not_a_decision(client, monkeypatch, url_name, args):
    def boom():
        raise EngineError("DATASET_LOAD_FAILED", "đọc dữ liệu lỗi")

    services.reset_caches()
    monkeypatch.setattr(engine_client, "load_dataset", boom)
    resp = client.get(reverse(url_name, args=args))
    html = resp.content.decode()
    assert 'data-status="ERROR"' in html and "DATASET_LOAD_FAILED" in html
    assert resp.status_code in (200, 503)
    assert not any(label in html for label in ("Khớp hồ sơ thu hồi", "Chưa thấy trong dữ liệu đã thu thập"))
