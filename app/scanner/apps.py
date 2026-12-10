import os
import sys
import threading

from django.apps import AppConfig
from django.conf import settings


def should_warm_up(argv: list[str], environ) -> bool:
    """Chỉ khởi động OCR trong tiến trình phục vụ request của ``runserver`` với engine thật.

    Bỏ qua: test, migrate, import và các lệnh khác; tiến trình cha của autoreloader (chỉ tiến trình con có
    ``RUN_MAIN=true`` phục vụ request); engine mock; ``RECALLLENS_OCR_WARMUP=False``.
    """
    if not getattr(settings, "RECALLLENS_OCR_WARMUP", True):
        return False
    if getattr(settings, "RECALLLENS_ENGINE", "real") != "real":
        return False
    if len(argv) < 2 or argv[1] != "runserver":
        return False
    return environ.get("RUN_MAIN") == "true" or "--noreload" in argv


def _warm_up() -> None:
    from . import engine_client

    seconds = engine_client.warm_up()
    if seconds is not None:
        sys.stderr.write(f"RecallLens: OCR engine ready ({seconds:.1f}s warm-up).\n")


class ScannerConfig(AppConfig):
    name = "scanner"
    verbose_name = "RecallLens - Kiểm tra sản phẩm"

    def ready(self):
        if should_warm_up(sys.argv, os.environ):
            threading.Thread(target=_warm_up, name="ocr-warmup", daemon=True).start()
