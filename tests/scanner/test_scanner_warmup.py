"""Khởi động OCR khi runserver chạy: chỉ đúng tiến trình, chỉ engine thật, không bao giờ làm hỏng server."""

import pytest

from scanner import apps, engine_client
from src.modeling.app_contract import EngineError

SERVE = ["manage.py", "runserver", "0.0.0.0:8010"]


@pytest.fixture
def real(settings):
    settings.RECALLLENS_ENGINE = "real"
    settings.RECALLLENS_OCR_WARMUP = True
    return settings


@pytest.mark.parametrize("argv, environ, expected", [
    (SERVE, {"RUN_MAIN": "true"}, True),                 # tiến trình con của autoreloader phục vụ request
    (SERVE + ["--noreload"], {}, True),                  # một tiến trình duy nhất
    (SERVE, {}, False),                                  # tiến trình cha của autoreloader: không phục vụ request
    (["manage.py", "migrate"], {"RUN_MAIN": "true"}, False),
    (["manage.py", "import_recalls"], {}, False),
    (["pytest", "-q"], {}, False),
])
def test_should_warm_up_only_in_serving_runserver_process(real, argv, environ, expected):
    assert apps.should_warm_up(argv, environ) is expected


def test_no_warm_up_with_mock_engine_or_when_disabled(settings):
    settings.RECALLLENS_ENGINE = "mock"
    assert not apps.should_warm_up(SERVE + ["--noreload"], {})
    assert engine_client.warm_up() is None
    settings.RECALLLENS_ENGINE = "real"
    settings.RECALLLENS_OCR_WARMUP = False
    assert not apps.should_warm_up(SERVE + ["--noreload"], {})


def test_warm_up_runs_one_ocr_on_a_synthetic_image(real, monkeypatch):
    seen = []

    class Engine:
        @staticmethod
        def extract_images(images):
            seen.append(images)
            return {"ocr_lines": [], "fields": {}}

    monkeypatch.setattr(engine_client, "_engine", lambda: Engine)
    assert isinstance(engine_client.warm_up(), float)
    assert len(seen) == 1 and len(seen[0]) == 1 and seen[0][0].size == (320, 96)


@pytest.mark.parametrize("error", [EngineError("ARTIFACTS_MISSING", "x"), RuntimeError("onnx")])
def test_warm_up_failure_never_raises(real, monkeypatch, error):
    def broken():
        raise error

    monkeypatch.setattr(engine_client, "_engine", broken)
    assert engine_client.warm_up() is None
