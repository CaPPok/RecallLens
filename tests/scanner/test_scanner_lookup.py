"""T4.05: trang chủ, tra cứu thủ công (/lookup/, TC05) và danh mục qua engine_client (engine mock)."""

import re

import pytest
from django.test import Client
from django.urls import reverse
from scanner_mock_data import A_ID, A_LOT, A_NAME, CONFIRM, UNCONFIRMED, stored_review, submit

from scanner import engine_client, services
from scanner import messages as M

TICKS = CONFIRM  # v0.8: một nút xác nhận; phạm vi trả lời ở trang kết quả
MANUAL = {"product_name": A_NAME, "batch_number": A_LOT, **TICKS}


def test_lookup_route_is_lookup_and_post_needs_csrf():
    assert reverse("scanner:manual") == "/lookup/"
    assert Client(enforce_csrf_checks=True).post("/lookup/", MANUAL).status_code == 403


def test_tc05_manual_lookup_and_edits_never_run_ocr(client, fake_engine):
    resp = client.post(reverse("scanner:manual"), MANUAL)
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    assert stored_review(client, rid)["decision"]["input_source"] == "MANUAL"

    # sửa trường rồi đối chiếu lại trên review của tra cứu tay
    resp = submit(client, reverse("scanner:verify", args=[rid]), {**MANUAL, "batch_number": "0999"}, scope="APPLIES")
    assert resp.status_code == 302
    html = client.get(resp["Location"]).content.decode()
    assert 'data-status="NOT_MATCHED"' in html
    assert stored_review(client, rid)["decision"]["input_source"] == "MANUAL"
    assert fake_engine.calls == 0  # không lần nào gọi extract_images
    assert stored_review(client, rid)["ocr_runs"] == 0


def test_manual_lookup_without_ticks_is_never_matched(client):
    resp = client.post(reverse("scanner:manual"), {"product_name": A_NAME, "batch_number": A_LOT, **UNCONFIRMED})
    html = client.get(resp["Location"]).content.decode()
    assert 'data-status="MATCHED"' not in html and 'data-status="UNCERTAIN"' in html


def test_manual_lookup_keeps_lot_as_string_with_leading_zeros(client):
    resp = submit(client, reverse("scanner:manual"), {"product_name": "BÁNH QUY MẪU B", "batch_number": "0001", **TICKS},
                  scope="APPLIES")
    rid = re.search(r"/scan/result/([0-9a-f]{32})/", resp["Location"]).group(1)
    stored = stored_review(client, rid)
    assert stored["corrections"]["batch_number"] == "0001" and isinstance(stored["corrections"]["batch_number"], str)
    assert 'data-status="MATCHED"' in client.get(resp["Location"]).content.decode()


@pytest.mark.usefixtures("catalog_db")
def test_home_has_four_field_tiles_and_stats_from_read_service(client):
    from recalls.repository import get_dataset_state

    html = client.get(reverse("scanner:home")).content.decode()
    for title in ("Tên sản phẩm", "Mã lô", "Ngày sản xuất, hạn sử dụng", "Khối lượng hoặc số lượng"):
        assert f">{title}" in html
    state = get_dataset_state()
    counts = state["counts"]
    assert f"<dd>{counts['clean'] + counts['review']}</dd>" in html  # số dòng từ DB, không hardcode
    assert f"<dd>{M.format_date(state['snapshot_label'])}</dd>" not in html  # bản demo: không hiện snapshot


@pytest.mark.usefixtures("catalog_db")
def test_catalog_uses_read_service_not_engine_dataset(client, monkeypatch):
    """Danh mục đọc list_records/get_record/get_dataset_state, không đi qua engine_client.load_dataset."""
    import recalls.repository as repo

    def not_allowed():
        raise AssertionError("danh mục không được đọc qua engine_client.load_dataset")

    monkeypatch.setattr(engine_client, "load_dataset", not_allowed)
    used = []
    for name in ("list_records", "get_record", "get_dataset_state"):
        real = getattr(repo, name)
        monkeypatch.setattr(repo, name, lambda *a, _r=real, _n=name, **k: used.append(_n) or _r(*a, **k))
    services.reset_caches()
    rec_id = client.get(reverse("scanner:recall_list")).content.decode().split('data-record="')[1].split('"')[0]
    assert client.get(reverse("scanner:recall_detail", args=[rec_id])).status_code == 200
    assert {"list_records", "get_record", "get_dataset_state"} <= set(used)


@pytest.mark.usefixtures("catalog_db")
def test_catalog_detail_does_not_expose_django_pk(client):
    from recalls.models import RecallRecord

    pk = RecallRecord.objects.order_by("pk").first().pk
    assert client.get(reverse("scanner:recall_detail", args=[str(pk)])).status_code == 404


def test_catalog_with_empty_database_is_dataset_empty_error_not_empty_list(client):
    for url in (reverse("scanner:recall_list"), reverse("scanner:recall_detail", args=["VN-X"])):
        resp = client.get(url)
        html = resp.content.decode()
        assert resp.status_code == 503 and 'data-status="ERROR"' in html and "DATASET_EMPTY" in html
    assert 'data-status="ERROR"' in client.get(reverse("scanner:home")).content.decode()


@pytest.mark.parametrize("url_name,args", [("scanner:home", []), ("scanner:recall_list", []),
                                           ("scanner:recall_detail", ["VN-X"])])
def test_read_service_exception_is_dataset_load_failed(client, monkeypatch, url_name, args):
    import recalls.repository as repo

    def boom(*a, **k):
        raise RuntimeError("database is locked")

    monkeypatch.setattr(repo, "get_dataset_state", boom)
    resp = client.get(reverse(url_name, args=args))
    html = resp.content.decode()
    assert 'data-status="ERROR"' in html and "DATASET_LOAD_FAILED" in html
    assert resp.status_code in (200, 503)
    assert not any(label in html for label in ("Khớp hồ sơ thu hồi", "Chưa thấy trong dữ liệu đã thu thập"))
