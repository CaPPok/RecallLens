"""Test scanner chạy trên config.settings (pytest.ini, pytest-django).

``tests/conftest.py`` đặt ``RECALLLENS_ENGINE=mock``: engine là ``src.modeling.app_api_mock`` và dữ liệu là
``MOCK_DATASET`` (hợp đồng mục 7). Ảnh tạm của test nằm ở thư mục tạm của pytest, không chạm ``tmp/uploads``.
"""

import io

import pytest

from scanner import engine_client, services


class FakeEngine:
    """Thay ``app_api_mock.extract_images``: đếm số lần gọi, cho điều khiển dòng OCR theo từng ảnh.

    - Mặc định (``pages is None``): gọi nguyên hàm mock thật (dòng OCR cố định, trường "SẢN PHẨM MẪU A", lô 0725).
    - ``engine.lines = [...]``: dòng OCR của ảnh đầu; ``engine.pages = [[...], [...]]``: dòng theo từng ảnh.
    - ``engine.raises = EngineError(...)``: giả lập lỗi kỹ thuật.
    Fields luôn do ``extract_app`` thật của src tính từ các dòng đó (giống mock và engine thật).
    """

    def __init__(self, original):
        self.original = original
        self.pages = None
        self.raises = None
        self.calls = 0
        self.image_counts = []

    @property
    def lines(self):
        return self.pages[0] if self.pages else None

    @lines.setter
    def lines(self, value):
        self.pages = [value]

    def extract_images(self, images, variant="original"):
        self.calls += 1
        self.image_counts.append(len(images))
        if self.raises is not None:
            raise self.raises
        if self.pages is None:
            return self.original(images, variant)
        from src.modeling.extraction import extract_app

        lines = []
        for i, _ in enumerate(images):
            page = self.pages[i] if i < len(self.pages) else []
            lines += [dict(line, image_index=i) for line in page]
        return {"ocr_lines": lines, "fields": extract_app(lines), "mock": True}


@pytest.fixture(autouse=True)
def fake_engine(monkeypatch, db, settings, tmp_path):  # db: session của Django lưu trong DB (config.settings)
    import src.modeling.app_api_mock as mock

    settings.RECALLLENS_ENGINE = "mock"
    settings.RECALLLENS_DATASET = "csv"
    settings.RECALLLENS_TMP_DIR = tmp_path / "uploads"
    engine = FakeEngine(mock.extract_images)
    monkeypatch.setattr(mock, "extract_images", engine.extract_images)
    services.reset_caches()
    yield engine
    services.reset_caches()


@pytest.fixture
def real_dataset(monkeypatch):
    """Dữ liệu thật (3 CSV trong data/processed) cho test danh mục; đi qua ``engine_client.load_dataset``."""
    import csv

    from src.modeling.app_contract import DATASET_COLUMNS

    folder = services.settings.REPO_ROOT / "data" / "processed"
    names = {"clean": "recall_batch_clean.csv", "review": "recall_batch_review.csv", "supplement": "recall_supplement.csv"}
    ds = {}
    for group, name in names.items():
        with open(folder / name, encoding="utf-8-sig", newline="") as f:
            ds[group] = [{c: row.get(c, "") for c in DATASET_COLUMNS} for row in csv.DictReader(f)]
    ds["version"] = "csv-2026-12-06"
    monkeypatch.setattr(engine_client, "load_dataset", lambda: ds)
    monkeypatch.setattr(engine_client, "dataset_version", lambda: ds["version"])
    services.reset_caches()
    return ds


@pytest.fixture
def catalog_db(db):
    """Snapshot thật (data/processed) nhập vào DB test bằng ``import_recalls``: nguồn của danh mục và trang chủ (T3.06)."""
    from django.core.management import call_command

    call_command("import_recalls", "--data-dir", str(services.settings.REPO_ROOT / "data" / "processed"),
                 stdout=io.StringIO())
    services.reset_caches()
