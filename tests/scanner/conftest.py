"""Test scanner chạy trên config.settings (pytest.ini, pytest-django); tests/conftest.py đặt RECALLLENS_ENGINE=mock."""

import io

import pytest
from django.core.cache import cache
from PIL import Image

from scanner import services

NAN_NAME = "Nestlé NAN OPTIPRO PLUS 2 800g"
NAN_LOT = "51700017C2"
NAN_OCR = [
    {"text": f"Tên sản phẩm: {NAN_NAME}", "confidence": 0.93, "polygon": []},
    {"text": f"LOT: {NAN_LOT}", "confidence": 0.88, "polygon": []},
]


class FakeEngine:
    """Thay RapidEngine trong test: không tải model, đếm số lần OCR."""

    def __init__(self, lines=None):
        self.lines = NAN_OCR if lines is None else lines
        self.calls = 0

    def recognize(self, arr):
        self.calls += 1
        return [dict(x) for x in self.lines]


@pytest.fixture(autouse=True)
def fake_engine(monkeypatch, db):  # db: session của Django lưu trong DB (config.settings)
    engine = FakeEngine()
    monkeypatch.setattr(services, "_create_engine", lambda: engine)
    services.reset_caches()
    cache.clear()
    yield engine
    services.reset_caches()


def image_bytes(fmt="PNG", size=(40, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 200, 200)).save(buf, fmt)
    return buf.getvalue()
