"""Quy ước kiến trúc (AGENTS.md mục 6): chỉ engine_client.py import src.modeling; app không chứa thuật toán OCR/M2."""

import re
from pathlib import Path

SCANNER = Path(__file__).resolve().parents[2] / "app" / "scanner"
IMPORT_SRC = re.compile(r"^\s*(?:from|import)\s+src\b", re.M)


def test_only_engine_client_imports_src():
    offenders = [p.name for p in SCANNER.rglob("*.py") if p.name != "engine_client.py" and IMPORT_SRC.search(p.read_text("utf-8"))]
    assert offenders == []
    assert IMPORT_SRC.search((SCANNER / "engine_client.py").read_text("utf-8"))


def test_engine_client_only_touches_the_contract_modules():
    text = (SCANNER / "engine_client.py").read_text("utf-8")
    imported = set(re.findall(r"src\.modeling\.(\w+)", text))
    assert imported <= {"app_contract", "app_api", "app_api_mock", "csv_dataset"}, imported


def test_app_does_not_call_legacy_engine_functions():
    banned = ("recognize_image", "RecallMatcher", "RapidEngine", "analyze_images", "to_query", "classify_date")
    for path in SCANNER.rglob("*.py"):
        text = path.read_text("utf-8")
        found = [name for name in banned if re.search(rf"\b{name}\b", text) and path.name != "engine_client.py"]
        assert not found, (path.name, found)
