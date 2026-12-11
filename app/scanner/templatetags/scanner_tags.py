"""Thẻ template dùng chung (base.html): ngày snapshot và disclaimer, lấy từ một nguồn duy nhất."""

import os

from django import template
from django.conf import settings
from django.contrib.staticfiles import finders
from django.templatetags.static import static

from .. import messages as P
from .. import services

register = template.Library()


@register.simple_tag
def snapshot_label() -> str:
    return P.format_date(services.data_label()) or "ngày chưa xác định"


@register.simple_tag
def site_disclaimer() -> str:
    return P.disclaimer(services.data_label())


@register.simple_tag
def static_v(path: str) -> str:
    """URL tĩnh kèm ``?v=<mtime>`` để trình duyệt không giữ CSS/JS cũ sau khi sửa (không cần build step)."""
    url = static(path)
    found = finders.find(path)
    try:
        return f"{url}?v={int(os.path.getmtime(found))}" if found else url
    except OSError:
        return url


@register.filter
def dash(value) -> str:
    """Giá trị trống hoặc chỉ là gạch ("-", "–") hiển thị thống nhất là "—"."""
    text = str(value or "").strip()
    return "—" if text in ("", "-", "–", "—") else text


@register.filter
def vn_date(value) -> str:
    """Ngày ISO ``YYYY-MM-DD`` -> ``dd/mm/yyyy`` khi hiện lên giao diện. Chuỗi khác (tháng, văn bản) giữ nguyên."""
    return P.format_date("" if value is None else str(value))


@register.filter
def status_tone(code: str) -> str:
    return P.status_display(code).tone

@register.simple_tag
def mock_engine() -> bool:
    """True khi RECALLLENS_ENGINE=mock: base.html hiện banner "DỮ LIỆU MÔ PHỎNG" (AGENTS.md quy tắc 9)."""
    return getattr(settings, "RECALLLENS_ENGINE", "real") == "mock"
