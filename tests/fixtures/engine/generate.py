"""Regenerate the engine fixtures from src/modeling/app_api_mock.py.

Run from the repo root:  python tests/fixtures/engine/generate.py
Every file here is fake data; tests/modeling/test_fixtures.py checks that the
files still match the mock and the contract.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from PIL import Image  # noqa: E402

from src.modeling import app_api_mock as mock  # noqa: E402
from src.modeling.app_contract import EngineError, decide_with_scope_answer  # noqa: E402

# v0.8 (contract 4.8): name and lot are confirmed by one user action; scope is answered afterwards for the one
# shown record (`decide_with_scope_answer`). `scope` below is that answer, or None for no scope step.
ALL = {"identity_verified": True, "batch_verified": True}
NONE: dict = {}

# fixture name -> (lot correction, product correction, confirmations, scope answer)
DECISIONS = {
    "decision_matched": ("0725", None, ALL, "APPLIES"),
    "decision_not_matched": ("9999", None, ALL, None),
    "decision_uncertain_0725_o725": ("O725", None, NONE, None),
    "decision_uncertain_o725_confirmed": ("O725", None, ALL, "APPLIES"),
    "decision_uncertain_lot_only": ("0001", "Tên chưa biết", ALL, "APPLIES"),
    "decision_uncertain_missing_batch": ("", None, ALL, "APPLIES"),
    "decision_uncertain_review_record": ("0042", "SỮA BỘT MẪU C", ALL, "APPLIES"),
    "decision_uncertain_conditional": ("", "KẸO DẺO MẪU E", ALL, "APPLIES"),
    "decision_uncertain_scope_question": ("0725", None, ALL, None),
    "decision_uncertain_scope_not_applicable": ("0725", None, ALL, "NOT_APPLICABLE"),
    "decision_uncertain_scope_undetermined": ("0725", None, ALL, "UNKNOWN"),
}


def build() -> dict:
    """Return {file stem: JSON-able content} for every fixture."""
    dataset = mock.MOCK_DATASET
    extracted = mock.extract_images([Image.new("RGB", (8, 8), "white")])
    out = {"dataset_min": dataset, "ocr_fields_matched": extracted}
    for name, (lot, product, confirmations, scope) in DECISIONS.items():
        corrections = {"batch_number": lot}
        if product:
            corrections["product_name"] = product
        if scope is None:
            out[name] = mock.decide(extracted["fields"], corrections, confirmations, dataset)
        else:
            out[name] = decide_with_scope_answer(mock.decide, extracted["fields"], corrections, confirmations,
                                                 dataset, scope)
    try:
        mock.decide(extracted["fields"], {"batch_number": "ERR"}, ALL, dataset)
    except EngineError as exc:
        out["engine_error_ocr_failed"] = dict(exc.to_dict(), mock=True)
    return out


if __name__ == "__main__":
    for stem, content in build().items():
        path = HERE / f"{stem}.json"
        path.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(path.relative_to(HERE.parents[2]))
