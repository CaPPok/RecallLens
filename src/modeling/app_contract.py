"""Shared contract between the engine and the Django app (docs/APP_INTEGRATION.md).

Both `app_api` (real engine) and `app_api_mock` import from here, so the app
catches a single `EngineError` class whichever engine is configured.
No Django import here.
"""
from __future__ import annotations

STATUSES = ("MATCHED", "NOT_MATCHED", "UNCERTAIN")

# 18 reason codes the app can receive from M2 (contract section 4.4).
# NAME_ONLY_BASELINE exists only for M0 (evaluation) and is not listed.
REASONS = {
    "MATCHED": ("EXACT_IDENTITY_BATCH_SCOPE", "ALL_BATCHES_SCOPE_VERIFIED"),
    "NOT_MATCHED": ("VERIFIED_LOT_ABSENT_FROM_SNAPSHOT", "NO_EXACT_RECORD_IN_SNAPSHOT"),
    "UNCERTAIN": (
        "MISSING_OR_UNVERIFIED_PRODUCT", "AMBIGUOUS_INPUT", "MARKET_NOT_VERIFIED",
        "CONDITIONAL_SCOPE_REVIEW", "VERIFY_PRODUCT_AND_LOCAL_SCOPE", "MULTIPLE_SCOPE_RECORDS",
        "MISSING_BATCH", "SOURCE_REVIEW_REQUIRED", "ATTRIBUTE_CONFLICT", "MULTIPLE_EXACT_RECORDS",
        "VERIFY_NOTICE_SCOPE", "VERIFY_OCR_IDENTITY_AND_BATCH", "NEAR_CANDIDATES_VERIFY",
        "VERIFY_OCR_FIELDS",
    ),
}

INPUT_SOURCES = ("OCR", "MANUAL")

CONFIRMATION_KEYS = ("identity_verified", "batch_verified", "scope_verified")

FIELD_KEYS = ("product_name", "batch_number", "manufacture_date", "expiry_date",
              "package_size", "manufacturer")

FIELD_STATES = ("AVAILABLE", "AMBIGUOUS", "MISSING", "SUGGESTED", "REVIEW_UNPARSED",
                "INVALID_DATE", "REFERENCE_ONLY", "RELATIVE_DURATION")

DECISION_KEYS = ("method", "status", "reason", "snapshot", "dataset_version", "input_source",
                 "evidence", "candidates", "disclaimer")

# Same order as src.modeling.matching.evidence().
EVIDENCE_KEYS = ("record_id", "recall_id", "product_name", "batch_number", "manufacturer",
                 "responsible_company", "package_size", "manufacture_date_norm",
                 "expiry_date_norm", "recall_scope", "geographic_scope", "document_number",
                 "source_url", "source_locator", "status_as_of_snapshot", "recall_reason")

APP_CANDIDATE_LIMIT = 10  # v0.5: fused name and lot candidates, unique record_id
CANDIDATE_EXTRA_KEYS = ("name_similarity", "batch_edit_distance")

DATASET_GROUPS = ("clean", "review", "supplement")

# Header of data/processed/recall_batch_*.csv, in file order (contract section 5.2).
DATASET_COLUMNS = (
    "record_id", "recall_id", "product_name", "product_category", "brand", "package_size",
    "batch_number", "manufacture_date", "expiry_date", "date_label", "manufacturer",
    "responsible_company", "declaration_number", "declaration_date_raw", "barcode",
    "recall_scope", "market", "geographic_scope", "notice_date", "notice_month",
    "document_number", "issuing_authority", "recall_type", "recall_reason",
    "recall_start_date", "recall_end_date", "status_as_of_snapshot", "source_url",
    "secondary_source_url", "source_locator", "verification_note", "matching_eligible",
    "retrieved_at", "source_file", "source_row", "source_description_raw",
    "manufacture_date_raw", "expiry_date_raw", "quality_flag", "source_table", "product_key",
    "batch_key", "batch_candidate_key", "manufacturer_key", "package_key",
    "manufacture_date_norm", "manufacture_date_state", "expiry_date_norm", "expiry_date_state",
    "notice_date_norm", "notice_date_state", "notice_month_norm", "batch_length",
    "batch_pattern", "leading_zero", "date_order_issue", "mfg_after_notice", "source_eligible",
    "duplicate_candidate", "same_product_batch_multiple_rows", "preprocessing_review_reason",
    "matching_eligible_clean",
)

MAX_IMAGES = 4
MAX_IMAGE_MB = 10

ERROR_CODES = ("INVALID_IMAGE", "OCR_FAILED", "ARTIFACTS_MISSING", "DATASET_EMPTY",
               "DATASET_INVALID", "DATASET_LOAD_FAILED")


class EngineError(Exception):
    """Technical failure; never a decision. `code` is one of ERROR_CODES."""

    def __init__(self, code: str, message: str):
        if code not in ERROR_CODES:
            raise ValueError(f"unknown EngineError code: {code}")
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message

    def to_dict(self) -> dict:
        """JSON-friendly form: {"code", "message"}."""
        return {"code": self.code, "message": self.message}


def apply_review_guard(decision: dict, review_ids: set[str]) -> dict:
    """Contract section 4.5: a review record never supports MATCHED.

    Input: decision from RecallMatcher.match, record_ids of the review group.
    Output: the same decision, or a copy downgraded to UNCERTAIN SOURCE_REVIEW_REQUIRED
    (evidence and candidates kept) when MATCHED rests on a review record.
    """
    if decision.get("status") == "MATCHED" and any(
            e.get("record_id") in review_ids for e in decision.get("evidence", [])):
        return dict(decision, status="UNCERTAIN", reason="SOURCE_REVIEW_REQUIRED")
    return decision


def validate_dataset(dataset) -> None:
    """Check `dataset` against contract section 5.

    Input: the dict returned by load_recall_dataset().
    Output: None; raises EngineError("DATASET_INVALID") on any violation and
    EngineError("DATASET_EMPTY") when all three groups are empty.
    """
    if not isinstance(dataset, dict):
        raise EngineError("DATASET_INVALID", "dataset phải là dict")
    missing = [g for g in (*DATASET_GROUPS, "version") if g not in dataset]
    if missing:
        raise EngineError("DATASET_INVALID", f"thiếu khóa: {missing}")
    version = dataset["version"]
    if not isinstance(version, str) or not version:
        raise EngineError("DATASET_INVALID", "version phải là chuỗi khác rỗng")
    seen: set[str] = set()
    columns = set(DATASET_COLUMNS)
    for group in DATASET_GROUPS:
        rows = dataset[group]
        if not isinstance(rows, list):
            raise EngineError("DATASET_INVALID", f"{group} phải là list")
        for i, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) != columns:
                raise EngineError("DATASET_INVALID", f"{group}[{i}] không đủ đúng 62 khóa")
            bad = [k for k, v in row.items() if not isinstance(v, str)]
            if bad:
                raise EngineError("DATASET_INVALID", f"{group}[{i}] có giá trị không phải str: {bad[:5]}")
            rid = row["record_id"]
            if not rid or rid in seen:
                raise EngineError("DATASET_INVALID", f"record_id rỗng hoặc trùng: {rid!r}")
            seen.add(rid)
    if not seen:
        raise EngineError("DATASET_EMPTY", "cả ba nhóm dữ liệu đều rỗng")
