"""App M2 v2: shared decision tree with scope-aware conflict checks and two-way retrieval."""
from functools import lru_cache
import re

from src.modeling.app_contract import APP_CANDIDATE_LIMIT, CONFIRMATION_KEYS
from src.modeling.extraction import to_query
from src.modeling.matching import RecallMatcher, evidence, similarity
from src.utils.data_utils import edit_distance, iso_date, name_key, text


IDENTITY_FIELDS = (("package_size", "package_key"), ("manufacturer", "manufacturer_key"),
                   ("responsible_company", "responsible_company"), ("geographic_scope", "geographic_scope"))
DATES = ("manufacture_date", "expiry_date")


def app_query(fields: dict, corrections: dict | None, confirmations: dict | None, source: str) -> dict:
    """Build a private query from OCR/manual inputs and explicit boolean confirmations."""
    query = to_query(fields, corrections, False)
    for field in ("responsible_company", "geographic_scope"):
        if corrections and field in corrections:
            query[field] = text(corrections[field])
    query.update({k: (confirmations or {}).get(k) is True for k in CONFIRMATION_KEYS})
    query["input_source"] = source
    return query


def _date(value):
    value = text(value)
    dmy = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", value)
    if dmy:
        day, month, year = dmy.groups()
        value = f"{year}-{month}-{day}"
    return iso_date(value)


def _attributes(query, row, include_dates):
    for field, key in IDENTITY_FIELDS:
        supplied, documented = name_key(query.get(field)), name_key(row.get(key))
        if supplied and documented:
            yield supplied == documented
    if include_dates:
        for field in DATES:
            supplied, documented = query.get(field), row.get(field + "_norm")
            if supplied and documented:
                yield supplied == documented


class AppMatcher(RecallMatcher):
    """Use the DSC exact-decision rules with app-specific retrieval and abstention checks."""

    def match(self, query: dict, method: str = "M2") -> dict:
        """Normalize a copy of the app query and return the public M2 decision."""
        if method != "M2":
            raise ValueError("AppMatcher only implements M2")
        normalized = dict(query)
        for field in DATES:
            normalized[field] = _date(query.get(field))
        mfg, expiry = (normalized[field] for field in DATES)
        normalized["invalid_dates"] = any(text(query.get(k)) and not normalized[k] for k in DATES) or bool(
            mfg and expiry and mfg > expiry)
        return super().match(normalized, method)

    def _candidates(self, q, n, b):
        names = [n] if n else [name_key(x) for x in q.get("suggested_product_names", []) if name_key(x)]

        @lru_cache(maxsize=None)
        def name_score(key):
            return max((similarity(name, key) for name in names), default=0.)

        @lru_cache(maxsize=None)
        def distance(key):
            if not b or not key:
                return None
            if abs(len(b) - len(key)) > 1:
                return 2  # outside retrieval threshold; never emitted
            return edit_distance(b.upper(), key.upper())

        ranked = []
        # validate_dataset guarantees unique record_id across the three groups.
        # A single pass unions both retrieval predicates before ranking and truncation.
        for row in self.all:
            lot, key = row["batch_key"], row["product_key"]
            bd = distance(lot)
            exact_name = bool(n and n == key)
            if bd is not None and bd > 1:
                continue
            ns = name_score(key)
            by_name = (exact_name or ns >= .85) and (not b or bd is not None or exact_name)
            by_lot = bd == 0 and row["recall_scope"] == "SPECIFIC_BATCH"
            if not (by_name or by_lot):
                continue
            comparisons = tuple(_attributes(q, row, row["recall_scope"] == "SPECIFIC_BATCH"))
            rank = (not exact_name, not (b and b == lot), False in comparisons, -sum(comparisons),
                    -ns, bd if bd is not None else 999, row["record_id"])
            ranked.append((rank, row, ns, bd))
        ranked.sort(key=lambda item: item[0])
        return [dict(evidence(row), name_similarity=round(ns, 4), batch_edit_distance=bd)
                for _, row, ns, bd in ranked[:APP_CANDIDATE_LIMIT]]

    def _conflicts(self, q, row):
        return not all(_attributes(q, row, include_dates=True))

    def _guard(self, q, named, supp, b, review_ids):
        if any(r["recall_scope"] != "ALL_BATCHES" for r in supp):
            return "CONDITIONAL_SCOPE_REVIEW", supp
        exact = [r for r in named if b and r["batch_key"] == b and r["recall_scope"] == "SPECIFIC_BATCH"]
        if supp:
            review = [r for r in supp + exact if r["record_id"] in review_ids]
            if review:
                return "SOURCE_REVIEW_REQUIRED", review
            if not any(all(_attributes(q, r, include_dates=False)) for r in supp):
                return "ATTRIBUTE_CONFLICT", supp
            if exact:
                return "MULTIPLE_SCOPE_RECORDS", supp + exact
        elif q["invalid_dates"]:
            return "ATTRIBUTE_CONFLICT", exact
        elif named and not exact and not any(all(_attributes(q, r, include_dates=False)) for r in named):
            return "ATTRIBUTE_CONFLICT", named
        return None
