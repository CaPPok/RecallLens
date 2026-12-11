"""Map trạng thái/lý do sang tiếng Việt (một chỗ duy nhất) và khung trang chung."""

import re
from pathlib import Path

from django.urls import reverse

from scanner import messages as P

MATCHING_SRC = Path(__file__).resolve().parents[2] / "src" / "modeling" / "matching.py"


def test_all_statuses_and_error_are_mapped():
    for code, tone in [("MATCHED", "matched"), ("NOT_MATCHED", "not-matched"),
                       ("UNCERTAIN", "uncertain"), ("ERROR", "error")]:
        d = P.status_display(code)
        assert d.code == code and d.tone == tone and d.label and d.headline and d.advice


def test_unknown_status_falls_back_to_error():
    assert P.status_display("SOMETHING_NEW").code == "ERROR"
    assert P.status_display(None).code == "ERROR"


def test_not_matched_wording_never_uses_safe():
    d = P.status_display("NOT_MATCHED")
    assert "an toàn" not in f"{d.label} {d.headline} {d.advice}".lower()


def test_every_engine_reason_code_has_vietnamese_text():
    codes = set(re.findall(r"result\('(?:MATCHED|NOT_MATCHED|UNCERTAIN)[^']*'\s*,\s*'([A-Z_]+)'", MATCHING_SRC.read_text("utf-8")))
    codes |= set(re.findall(r"else 'NOT_MATCHED','([A-Z_]+)'", MATCHING_SRC.read_text("utf-8")))
    assert codes, "không đọc được mã lý do từ matching.py"
    assert codes <= set(P.REASONS), codes - set(P.REASONS)


def test_disclaimer_text_and_snapshot_format():
    text = P.disclaimer("2026-12-06")
    assert text == ("Đối chiếu với dữ liệu thu hồi đã thu thập đến 06/12/2026. Kết quả chưa tìm thấy không xác nhận "
                    "sản phẩm an toàn hoặc không thuộc thông báo mới. Vui lòng kiểm tra nguồn chính thức khi cần.")


def test_evidence_view_drops_non_http_urls():
    assert P.evidence_view({"source_url": "javascript:alert(1)"})["source_url"] == ""
    assert P.evidence_view({"source_url": "https://vfa.gov.vn/x.pdf"})["source_url"] == "https://vfa.gov.vn/x.pdf"


def test_base_layout_navbar_footer(client, real_dataset):
    html = client.get(reverse("scanner:manual")).content.decode()
    assert 'name="viewport"' in html and 'lang="vi"' in html
    for label in ("Trang chủ", "Quét ảnh", "Tra cứu", "Danh mục"):
        assert label in html
    for route in ("scanner:home", "scanner:manual"):
        page = client.get(reverse(route)).content.decode()
        for nav_class in ("rl-navlink", "rl-tab"):
            assert f'class="{nav_class}" href="{reverse("research:index")}"' in page
        assert "Nghiên cứu" in page
    for name in ("scanner:home", "scanner:upload", "scanner:manual", "scanner:recall_list"):
        assert f'href="{reverse(name)}"' in html, name
    assert 'nav-link disabled' not in html
    assert "Snapshot" not in html and "snapshot <strong>" not in html
    assert re.search(r'aria-current="page"><svg[^>]*>.*?</svg>Tra cứu</a>', html)


def test_data_label_prefers_iso_date_then_version():
    assert P.data_label("csv-2026-12-06") == "2026-12-06"
    assert P.data_label("2026-12-06#3") == "2026-12-06"
    assert P.data_label("fixture-1") == "fixture-1"
    assert P.data_label("") == ""
    # phiên bản không phải ngày thì không đặt vào chỗ của ngày (rà soát 10/12)
    assert P.disclaimer("fixture-1").startswith("Đối chiếu với dữ liệu thu hồi phiên bản fixture-1. Kết quả chưa tìm thấy")
    assert "thu thập đến fixture-1" not in P.disclaimer("fixture-1")


def test_mock_mode_keeps_banner_without_footer(client):
    html = client.get(reverse("scanner:manual")).content.decode()
    assert "DỮ LIỆU MÔ PHỎNG" in html  # quy tắc 9: nhãn mô phỏng luôn hiện
    assert "snapshot <strong>fixture-1</strong>" not in html


def test_every_engine_error_code_has_a_user_message_and_status():
    from src.modeling.app_contract import ERROR_CODES

    for code in ERROR_CODES:
        status, message = P.engine_error_display(code)
        assert status in (400, 500, 503) and message and "an toàn" not in message
    assert P.engine_error_display("SOMETHING_NEW")[0] == 500
