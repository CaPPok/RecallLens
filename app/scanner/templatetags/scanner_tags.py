"""Thẻ template dùng chung (base.html): ngày snapshot và disclaimer, lấy từ một nguồn duy nhất."""

from django import template
from django.conf import settings

from .. import presentation as P
from .. import services

register = template.Library()


@register.simple_tag
def snapshot_label() -> str:
    return P.format_date(services.engine_snapshot()) or "ngày chưa xác định"


@register.simple_tag
def site_disclaimer() -> str:
    return P.disclaimer(services.engine_snapshot())


@register.filter
def status_tone(code: str) -> str:
    return P.status_display(code).tone

@register.simple_tag
def mock_engine() -> bool:
    """True khi RECALLLENS_ENGINE=mock: base.html hiện banner "DỮ LIỆU MÔ PHỎNG" (AGENTS.md quy tắc 9)."""
    return getattr(settings, "RECALLLENS_ENGINE", "real") == "mock"
