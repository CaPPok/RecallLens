"""engine_client: chọn engine/dữ liệu theo cấu hình; mọi lỗi kỹ thuật thành EngineError (hợp đồng v0.3 mục 6)."""

import importlib

import pytest

from scanner import engine_client
from src.modeling.app_contract import EngineError


@pytest.fixture
def missing_modules(monkeypatch):
    """Giả lập T2.05 chưa xong: ``app_api`` và ``csv_dataset`` không import được."""
    real_import = importlib.import_module

    def fake(name, *a, **k):
        if name in (engine_client.REAL_MODULE, engine_client.CSV_MODULE):
            raise ImportError(f"No module named '{name}'")
        return real_import(name, *a, **k)

    monkeypatch.setattr(engine_client.importlib, "import_module", fake)


def test_engine_is_chosen_by_setting(settings):
    settings.RECALLLENS_ENGINE = "mock"
    assert engine_client._engine().__name__ == engine_client.MOCK_MODULE
    assert engine_client.is_mock()


@pytest.mark.parametrize("call", [
    lambda: engine_client.extract_images([]),
    lambda: engine_client.decide({}, None, {}, {}, input_source="OCR"),
])
def test_real_engine_missing_is_artifacts_missing(settings, missing_modules, call):
    settings.RECALLLENS_ENGINE = "real"
    with pytest.raises(EngineError) as exc:
        call()
    assert exc.value.code == "ARTIFACTS_MISSING"


def test_real_csv_dataset_missing_is_dataset_load_failed_not_mock_data(settings, missing_modules):
    settings.RECALLLENS_ENGINE = "real"
    settings.RECALLLENS_DATASET = "csv"
    with pytest.raises(EngineError) as exc:
        engine_client.load_dataset()
    assert exc.value.code == "DATASET_LOAD_FAILED"


def test_mock_csv_dataset_falls_back_to_mock_dataset(settings, missing_modules):
    settings.RECALLLENS_ENGINE = "mock"
    settings.RECALLLENS_DATASET = "csv"
    assert engine_client.load_dataset()["version"] == "fixture-1"


def test_db_dataset_exception_is_wrapped(settings, monkeypatch):
    settings.RECALLLENS_DATASET = "db"

    def boom():
        raise RuntimeError("database is locked")

    monkeypatch.setattr("recalls.repository.load_recall_dataset", boom)
    with pytest.raises(EngineError) as exc:
        engine_client.load_dataset()
    assert exc.value.code == "DATASET_LOAD_FAILED" and "database is locked" in exc.value.message


def test_db_dataset_engine_error_passes_through(settings, monkeypatch):
    settings.RECALLLENS_DATASET = "db"

    def empty():
        raise EngineError("DATASET_EMPTY", "rỗng")

    monkeypatch.setattr("recalls.repository.load_recall_dataset", empty)
    with pytest.raises(EngineError) as exc:
        engine_client.load_dataset()
    assert exc.value.code == "DATASET_EMPTY"


def test_unexpected_ocr_exception_is_ocr_failed(settings, monkeypatch):
    settings.RECALLLENS_ENGINE = "mock"

    def boom(images):
        raise ValueError("onnx crashed")

    monkeypatch.setattr("src.modeling.app_api_mock.extract_images", boom)
    with pytest.raises(EngineError) as exc:
        engine_client.extract_images([])
    assert exc.value.code == "OCR_FAILED"


def test_dataset_version_never_raises(settings, missing_modules):
    settings.RECALLLENS_ENGINE = "real"
    settings.RECALLLENS_DATASET = "csv"
    assert engine_client.dataset_version() == ""
