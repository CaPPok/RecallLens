"""Nơi DUY NHẤT của app import ``src.modeling`` (AGENTS.md mục 6, docs/APP_INTEGRATION.md v0.3).

Chọn engine theo ``RECALLLENS_ENGINE`` (``real`` -> ``src.modeling.app_api``, ``mock`` ->
``src.modeling.app_api_mock``) và dữ liệu theo ``RECALLLENS_DATASET`` (``db`` ->
``recalls.repository.load_recall_dataset``, ``csv`` -> ``src.modeling.csv_dataset``).
Module engine được import lười, nên thiếu ``app_api`` (T2.05 chưa xong) chỉ làm hỏng đúng
chức năng cần engine thật: trang báo lỗi ``ARTIFACTS_MISSING``, không bao giờ thành kết quả đối chiếu.

Mọi lỗi kỹ thuật đi ra ở đây là ``EngineError`` (6 mã ở hợp đồng mục 6). App không tự viết lại OCR,
trích xuất hay đối sánh.
"""

from __future__ import annotations

import importlib
import logging
import time
from types import ModuleType

from django.conf import settings

from src.modeling.app_contract import (  # hằng số + lỗi dùng chung, không import OCR/Django
    SCOPE_ANSWERS, EngineError, scope_answer)

log = logging.getLogger(__name__)

__all__ = ["EngineError", "SCOPE_ANSWERS", "scope_answer", "is_mock", "extract_images", "load_dataset", "dataset_version", "decide", "parse_date"]

REAL_MODULE = "src.modeling.app_api"
MOCK_MODULE = "src.modeling.app_api_mock"
CSV_MODULE = "src.modeling.csv_dataset"


def is_mock() -> bool:
    return getattr(settings, "RECALLLENS_ENGINE", "real") == "mock"


def _engine() -> ModuleType:
    name = MOCK_MODULE if is_mock() else REAL_MODULE
    try:
        return importlib.import_module(name)
    except ImportError as exc:  # chưa có module (T2.05), hoặc thiếu gói OCR
        log.error("Không import được %s: %s", name, exc)
        raise EngineError(
            "ARTIFACTS_MISSING",
            f"Không import được {name} ({exc}). Engine thật chưa sẵn sàng; "
            "đặt RECALLLENS_ENGINE=mock để chạy thử bằng dữ liệu mô phỏng.",
        ) from exc


def parse_date(text: str) -> dict:
    """Ngày trong một chuỗi (dòng OCR) -> ``{"value", "precision"}`` (hợp đồng v0.5 mục 3.3).

    ``precision`` "day" -> ``YYYY-MM-DD`` (chỉ dạng này được điền vào NSX/HSD); "month", "year"; "" nếu không có ngày.
    """
    return _engine().parse_date(text)


def extract_images(images: list) -> dict:
    """OCR 1–4 ảnh PIL và trích xuất 6 trường. Trả ``{"ocr_lines", "fields", "seconds", ...}``.

    ``seconds`` là thời gian gọi engine (do client đo). Lỗi kỹ thuật là ``EngineError``.
    """
    module = _engine()
    started = time.perf_counter()
    try:
        result = module.extract_images(images)
    except EngineError:
        raise
    except Exception as exc:  # noqa: BLE001 - lỗi lạ trong OCR không được thành kết quả đối chiếu
        log.exception("extract_images thất bại")  # không log ảnh hay nội dung
        raise EngineError("OCR_FAILED", f"{type(exc).__name__}: {exc}") from exc
    return dict(result, seconds=round(time.perf_counter() - started, 2))


def load_dataset() -> dict:
    """``{"clean", "review", "supplement": list[dict], "version": str}``.

    Mock LUÔN dùng ``MOCK_DATASET`` (hợp đồng v0.3 mục 7.1), bất kể ``RECALLLENS_DATASET``; engine thật chọn
    nguồn theo ``RECALLLENS_DATASET`` (``db`` hoặc ``csv``).
    """
    if is_mock():  # KI-05: mock không đụng DB hay CSV thật; UI hiện banner "DỮ LIỆU MÔ PHỎNG"
        return _engine().MOCK_DATASET
    if getattr(settings, "RECALLLENS_DATASET", "csv") == "db":
        try:
            from recalls.repository import load_recall_dataset

            return load_recall_dataset()
        except EngineError:
            raise
        except Exception as exc:  # noqa: BLE001 - mọi lỗi đọc DB -> DATASET_LOAD_FAILED (hợp đồng mục 5)
            log.exception("load_recall_dataset (db) thất bại")
            raise EngineError("DATASET_LOAD_FAILED", f"{type(exc).__name__}: {exc}") from exc
    try:
        module = importlib.import_module(CSV_MODULE)
    except ImportError as exc:
        raise EngineError(
            "DATASET_LOAD_FAILED",
            f"Chưa có {CSV_MODULE} (T2.05). Đặt RECALLLENS_DATASET=db sau khi import dữ liệu.",
        ) from exc
    try:
        return module.load_recall_dataset()
    except EngineError:
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("load_recall_dataset (csv) thất bại")
        raise EngineError("DATASET_LOAD_FAILED", f"{type(exc).__name__}: {exc}") from exc


def dataset_version() -> str:
    """Phiên bản dữ liệu để hiện ở chân trang. Không raise; chuỗi rỗng nếu chưa xác định."""
    try:
        if not is_mock() and getattr(settings, "RECALLLENS_DATASET", "csv") == "db":
            from recalls.repository import dataset_version as db_version

            return db_version()
        return str(load_dataset().get("version", ""))
    except Exception:  # noqa: BLE001 - chân trang không được làm hỏng trang
        log.warning("Không xác định được phiên bản dữ liệu", exc_info=True)
        return ""


def decide(fields: dict, corrections: dict | None, confirmations: dict, dataset: dict,
           *, input_source: str = "OCR") -> dict:
    """Đối sánh M2. Cờ xác nhận CHỈ lấy từ ``confirmations`` (do người dùng chọn)."""
    return _engine().decide(fields, corrections, confirmations, dataset, input_source=input_source)

