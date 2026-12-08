"""Map trạng thái/lý do sang tiếng Việt (một chỗ duy nhất) và khung trang chung."""

import re
from pathlib import Path

from django.urls import reverse

from scanner import presentation as P
from scanner import services

MATCHING_SRC = Path(services.ROOT) / "src" / "modeling" / "matching.py"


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


def test_base_layout_navbar_footer(client):
    html = client.get(reverse("scanner:manual")).content.decode()
    assert 'name="viewport"' in html and 'lang="vi"' in html
    for label in ("Trang chủ", "Kiểm tra sản phẩm", "Tra cứu", "Danh mục thu hồi", "Nghiên cứu"):
        assert label in html
    # Trang chủ, Danh mục trỏ tới route của scanner; Nghiên cứu (TV1) chưa có -> link vô hiệu, trang không lỗi.
    assert f'href="{reverse("scanner:recall_list")}"' in html and f'href="{reverse("scanner:home")}"' in html
    assert re.search(r'class="nav-link disabled" href="#"[^>]*aria-disabled="true">Nghiên cứu', html)
    assert "snapshot <strong>06/12/2026</strong>" in html
    assert 'aria-current="page">Tra cứu' in html
