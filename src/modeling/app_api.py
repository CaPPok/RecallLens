"""Real engine for the Django app (docs/APP_INTEGRATION.md v0.3, T2.05).

Same signatures as `app_api_mock`. Reuses the DSC code unchanged: `ocr.RapidEngine`,
`extraction.extract`/`to_query`, `matching.RecallMatcher` (M2). `pipeline.analyze_images`
is kept as is for the research scripts. No Django import.

- `extract_images`: 1–4 PIL images -> {"ocr_lines", "fields"}. The OCR engine is
  created lazily once per process.
- `decide`: M2 on the dataset passed in. The three confirmation flags come only from
  `confirmations`; a review record never supports MATCHED (section 4.5). The dataset is
  validated and the matcher built once per `dataset["version"]`.
- Technical failures raise `EngineError`; they never become a decision.
"""
from __future__ import annotations

import threading

from PIL import Image

from src.modeling.app_contract import (CONFIRMATION_KEYS, DATASET_GROUPS, INPUT_SOURCES,
                                       MAX_IMAGE_MB, MAX_IMAGES, EngineError,
                                       apply_review_guard, validate_dataset)
from src.modeling.extraction import extract_app, to_query
from src.modeling.matching import RecallMatcher, evidence, similarity
from src.utils.data_utils import batch_key, name_key

__all__ = ["EngineError", "extract_images", "decide", "VARIANTS", "MAX_IMAGE_PIXELS"]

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


def _matcher_for(dataset) -> tuple[RecallMatcher, frozenset]:
    """Matcher and review record_ids for this dataset, validated and built once per version."""
    version = dataset.get("version") if isinstance(dataset, dict) else None
    with _MATCHER_LOCK:
        if version and _MATCHER["version"] == version:
            return _MATCHER["matcher"], _MATCHER["review_ids"]
    validate_dataset(dataset)  # DATASET_INVALID / DATASET_EMPTY
    matcher = RecallMatcher(*(dataset[g] for g in DATASET_GROUPS))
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
    query = to_query(fields, corrections, False)
    # Rule 5: flags come only from what the user ticked; to_query's flags are discarded.
    query.update({k: (confirmations or {}).get(k) is True for k in CONFIRMATION_KEYS})
    query["input_source"] = input_source
    decision = apply_review_guard(matcher.match(query, "M2"), review_ids)
    decision = apply_lot_guard(decision, query, matcher)
    return dict(decision, dataset_version=dataset["version"], input_source=input_source)


def apply_lot_guard(decision: dict, query: dict, matcher: RecallMatcher, limit: int = 10) -> dict:
    """Contract section 4.6 (v0.4, KI-07): the name matches no record, but the lot equals exactly (str, leading zeros
    kept, case ignored as in M2's near-lot check, no O/0 or I/1 swap) the lot of a clean or review record -> UNCERTAIN NEAR_CANDIDATES_VERIFY with those
    records as candidates, instead of NOT_MATCHED NO_EXACT_RECORD_IN_SNAPSHOT. `matching.py` is unchanged.

    Input: M2 decision, the query sent to M2, the matcher. Output: the same decision or a downgraded copy.
    """
    if decision.get("status") != "NOT_MATCHED" or decision.get("reason") != "NO_EXACT_RECORD_IN_SNAPSHOT":
        return decision
    b = batch_key(query.get("batch_number"))
    if not b:
        return decision
    n = name_key(query.get("product_name"))
    hits = sorted((r for r in matcher.clean + matcher.review if (r.get("batch_key") or "").upper() == b.upper()),
                  key=lambda r: (-similarity(n, r["product_key"]), r["record_id"]))
    if not hits:
        return decision
    seen = {c.get("record_id") for c in decision.get("candidates", [])}
    extra = [dict(evidence(r), name_similarity=round(similarity(n, r["product_key"]), 4), batch_edit_distance=0)
             for r in hits if r["record_id"] not in seen]
    return dict(decision, status="UNCERTAIN", reason="NEAR_CANDIDATES_VERIFY",
                candidates=(list(decision.get("candidates", [])) + extra)[:limit])


def reset_caches() -> None:
    """Drop the cached matcher (tests, or after replacing the dataset in place)."""
    with _MATCHER_LOCK:
        _MATCHER.update(version=None, matcher=None, review_ids=frozenset())
