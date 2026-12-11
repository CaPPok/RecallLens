"""Real engine for the Django app (docs/APP_INTEGRATION.md v0.8).

Same signatures as `app_api_mock`. Shares the DSC decision tree: `ocr.RapidEngine`,
`extraction.extract`/`to_query`, `matching_app.AppMatcher` (M2). `pipeline.analyze_images`
is kept as is for the research scripts. No Django import.

- `extract_images`: 1–4 PIL images -> {"ocr_lines", "fields"}. The OCR engine is
  created lazily once per process.
- `decide`: M2 on the dataset passed in. Name and lot confirmations come only from
  `confirmations`; scope only from `confirmations["scope"]` bound to one record and this dataset
  version (v0.8, section 4.8); a review record never supports MATCHED (section 4.5). The dataset is
  validated and the matcher built once per `dataset["version"]`.
- Technical failures raise `EngineError`; they never become a decision.
"""
from __future__ import annotations

import threading

from PIL import Image

from src.modeling.app_contract import (DATASET_GROUPS, INPUT_SOURCES,
                                       MAX_IMAGE_MB, MAX_IMAGES, EngineError,
                                       apply_review_guard, validate_dataset)
from src.modeling.dates import parse_date_app
from src.modeling.extraction import extract_app
from src.modeling.matching import evidence, similarity
from src.modeling.matching_app import AppMatcher, app_query
from src.utils.data_utils import batch_key, name_key

__all__ = ["EngineError", "extract_images", "decide", "parse_date", "VARIANTS", "MAX_IMAGE_PIXELS"]

VARIANTS = ("original", "gray_resize", "clahe", "adaptive_threshold")
# A PIL image carries no file size, so the 10 MB upload limit (MAX_IMAGE_MB, checked on
# the bytes by the scanner Form) is backed here by a decoded-size limit of the same order:
# a 10 MB phone JPEG is at most ~50 megapixels.
MAX_IMAGE_PIXELS = 50_000_000

_ENGINE = None
_ENGINE_LOCK = threading.Lock()  # one OCR call at a time: CPU-bound, avoids oversubscription
_MATCHER_LOCK = threading.Lock()
_MATCHER: dict[str, object] = {"version": None, "matcher": None, "review_ids": frozenset()}


# --------------------------------------------------------------------------- OCR


def _create_engine():
    from src.modeling.ocr import RapidEngine

    return RapidEngine("cpu")


def _get_engine():
    """OCR engine, created once. Any failure to create it is ARTIFACTS_MISSING."""
    global _ENGINE
    with _ENGINE_LOCK:
        if _ENGINE is None:
            try:
                _ENGINE = _create_engine()
            except Exception as exc:  # noqa: BLE001 - missing package, model file, or model download
                raise EngineError("ARTIFACTS_MISSING",
                                  f"không khởi tạo được OCR ({type(exc).__name__}: {exc})") from exc
        return _ENGINE


def _check_images(images) -> list[Image.Image]:
    if not isinstance(images, (list, tuple)) or not 1 <= len(images) <= MAX_IMAGES:
        raise EngineError("INVALID_IMAGE", f"cần 1–{MAX_IMAGES} ảnh")
    out = []
    for i, im in enumerate(images):
        if not isinstance(im, Image.Image):
            raise EngineError("INVALID_IMAGE", f"ảnh {i + 1} phải là PIL.Image.Image")
        if im.width * im.height > MAX_IMAGE_PIXELS:
            raise EngineError("INVALID_IMAGE", f"ảnh {i + 1} vượt {MAX_IMAGE_PIXELS:,} điểm ảnh "
                                               f"(tương đương giới hạn {MAX_IMAGE_MB} MB)")
        try:
            im.load()
        except (OSError, ValueError, SyntaxError) as exc:  # truncated or corrupt image data
            raise EngineError("INVALID_IMAGE", f"ảnh {i + 1} hỏng: {exc}") from exc
        out.append(im)
    return out


def extract_images(images: list[Image.Image], variant: str = "original") -> dict:
    """OCR and rule-based field extraction (labels matched ignoring diacritics, KI-04).

    Input: 1–4 PIL images of the same product, variant name (VARIANTS).
    Output: {"ocr_lines": [{"text", "confidence", "polygon", "image_index"}], "fields": {...}}
    (contract section 3). Raises EngineError("INVALID_IMAGE" | "OCR_FAILED" |
    "ARTIFACTS_MISSING"); ValueError for an unknown variant.
    """
    if variant not in VARIANTS:
        raise ValueError(f"variant không hợp lệ: {variant!r}")
    checked = _check_images(images)
    engine = _get_engine()
    from src.modeling.ocr import recognize_image

    lines = []
    with _ENGINE_LOCK:
        for index, im in enumerate(checked):
            try:
                found = recognize_image(engine, im, variant)
            except Exception as exc:  # noqa: BLE001 - any OCR runtime failure is technical
                raise EngineError("OCR_FAILED", f"ảnh {index + 1}: {type(exc).__name__}: {exc}") from exc
            lines.extend(dict(line, image_index=index) for line in found)
    return {"ocr_lines": lines, "fields": extract_app(lines)}


# --------------------------------------------------------------------------- Matching


def _matcher_for(dataset) -> tuple[AppMatcher, frozenset]:
    """Matcher and review record_ids for this dataset, validated and built once per version."""
    version = dataset.get("version") if isinstance(dataset, dict) else None
    with _MATCHER_LOCK:
        if version and _MATCHER["version"] == version:
            return _MATCHER["matcher"], _MATCHER["review_ids"]
    validate_dataset(dataset)  # DATASET_INVALID / DATASET_EMPTY
    matcher = AppMatcher(*(dataset[g] for g in DATASET_GROUPS))
    review_ids = frozenset(r["record_id"] for r in dataset["review"])
    with _MATCHER_LOCK:
        _MATCHER.update(version=version, matcher=matcher, review_ids=review_ids)
    return matcher, review_ids


def decide(fields: dict, corrections: dict | None, confirmations: dict | None, dataset: dict,
           *, input_source: str = "OCR") -> dict:
    """M2 decision (contract section 4).

    Input: fields from extract_images (or built for manual lookup), corrections typed by
    the user, confirmations ticked by the user, dataset from load_recall_dataset(),
    input_source "OCR" | "MANUAL".
    Output: decision dict (method, status, reason, snapshot, dataset_version, input_source,
    evidence, candidates, disclaimer). Raises EngineError("DATASET_INVALID" |
    "DATASET_EMPTY") and ValueError for an unknown input_source.
    """
    if input_source not in INPUT_SOURCES:
        raise ValueError(f"input_source phải thuộc {INPUT_SOURCES}: {input_source!r}")
    matcher, review_ids = _matcher_for(dataset)
    query = app_query(fields, corrections, confirmations, input_source, dataset_version=dataset["version"])
    decision = apply_review_guard(matcher.match(query, "M2"), review_ids)
    decision = add_batch_references(decision, query, matcher)
    return dict(decision, dataset_version=dataset["version"], input_source=input_source)


def parse_date(value: str) -> dict:
    """Contract section 3.3 (v0.6): date in a text -> {"value", "precision"}.

    precision "day" -> value "YYYY-MM-DD" (the only form that may fill NSX/HSD); "month" -> "YYYY-MM";
    "year" -> "YYYY"; "" -> no date. See `src/modeling/dates.py`. No digit is changed or guessed.
    """
    iso, precision = parse_date_app(value)
    return {"value": iso, "precision": precision}


def _same_batch(query: dict, matcher: AppMatcher) -> list[dict]:
    b = batch_key(query.get("batch_number")).upper()
    if not b:
        return []
    n = name_key(query.get("product_name"))
    return sorted((r for r in matcher.clean + matcher.review if (r.get("batch_key") or "").upper() == b),
                  key=lambda r: (-similarity(n, r["product_key"]), r["record_id"]))


def add_batch_references(decision: dict, query: dict, matcher: AppMatcher, limit: int = 20) -> dict:
    """Contract section 4.7 (v0.6): every decision carries `batch_references`, the clean/review records whose lot
    equals the query lot (exact str, leading zeros kept, case ignored, no O/0 swap), minus those already in `evidence`, at most `limit`.
    Reference only: they never change `status` or `reason`."""
    shown = {e.get("record_id") for e in decision.get("evidence", [])}
    n = name_key(query.get("product_name"))
    refs = [dict(evidence(r), name_similarity=round(similarity(n, r["product_key"]), 4))
            for r in _same_batch(query, matcher) if r["record_id"] not in shown]
    return dict(decision, batch_references=refs[:limit])


def reset_caches() -> None:
    """Drop the cached matcher (tests, or after replacing the dataset in place)."""
    with _MATCHER_LOCK:
        _MATCHER.update(version=None, matcher=None, review_ids=frozenset())
