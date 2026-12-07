import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "app"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tests.scanner.settings_dev")

import django  # noqa: E402

django.setup()

from django.test.utils import setup_test_environment  # noqa: E402

try:
    setup_test_environment()
except RuntimeError:  # đã được gọi trước đó trong cùng tiến trình
    pass

import pytest  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.test import Client  # noqa: E402
from PIL import Image  # noqa: E402

from scanner import services  # noqa: E402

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
def fake_engine(monkeypatch):
    engine = FakeEngine()
    monkeypatch.setattr(services, "_create_engine", lambda: engine)
    services.reset_caches()
    cache.clear()
    yield engine
    services.reset_caches()


@pytest.fixture
def client():
    return Client()


def image_bytes(fmt="PNG", size=(40, 30)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, (200, 200, 200)).save(buf, fmt)
    return buf.getvalue()
