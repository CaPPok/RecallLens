"""App M2 v2: shared decision tree with scope-aware conflict checks and two-way retrieval.

v0.7: near product names (missing words, missing diacritics) are candidates, also for all-batch records.
v0.8 (contract section 4.8): the app decision tree lives here (`AppMatcher.match`); `matching.RecallMatcher`
(DSC research, M2 oracle) is unchanged.
- Confirming the lot means "these are the characters I read"; it no longer narrows candidates. Near or look-alike
  lots of a similar product stay candidates, and when no qualifying exact record exists they give UNCERTAIN.
- Scope is answered per shown record (`scope_answer` = {"record_id", "answer"}), never as a bare flag.
  APPLIES lets the remaining rules decide; NOT_APPLICABLE / UNKNOWN stay UNCERTAIN.
- A confirmed name and lot absent from the snapshot gives NOT_MATCHED without a scope answer (there is no record
  whose scope could be read), but only when no relevant near candidate remains."""
from collections import Counter
from functools import lru_cache
import re

from src.modeling.app_contract import APP_CANDIDATE_LIMIT, CONFIRMATION_KEYS, bound_scope_answer
from src.modeling.extraction import fold_diacritics, to_query
from src.modeling.matching import SNAPSHOT, RecallMatcher, evidence, similarity

DISCLAIMER = "Đối chiếu snapshot chọn lọc; không xác nhận an toàn hay trạng thái thu hồi hiện tại."
from src.utils.data_utils import batch_key, edit_distance, iso_date, name_key, text


IDENTITY_FIELDS = (("package_size", "package_key"), ("manufacturer", "manufacturer_key"),
                   ("responsible_company", "responsible_company"), ("geographic_scope", "geographic_scope"))
DATES = ("manufacture_date", "expiry_date")

# Near lots (contract section 4.6): lots within one edit or with the same look-alike shape are candidates, whether
# or not the lot was confirmed (v0.8; v0.7 dropped them once the lot box was ticked).
# The shape only offers candidates for review; it never confirms a lot and never rewrites one.
LOOKALIKE = str.maketrans({"O": "0", "I": "1", "L": "1", "S": "5", "B": "8", "Z": "2", "G": "6"})
LOT_SEPARATORS = re.compile(r"[\s./_-]+")


def lot_shape(value) -> str:
    """Lot code -> visual shape: upper case, separators dropped, look-alike glyphs merged
    (O/0, I/L/1, S/5, B/8, Z/2, G/6). Two lots with the same shape may be one lot misread."""
    return LOT_SEPARATORS.sub("", text(value).upper()).translate(LOOKALIKE)


# Near product names (contract v0.7, section 4.6). Candidates only: a near name never becomes evidence.
NAME_RATIO = .85            # SequenceMatcher ratio, on the name as typed or with diacritics removed
GENERIC_TOKEN_SHARE = .05   # a word in more than 5% of the distinct record names is generic (category, brand)
MIN_SHARED_TOKENS = 2       # distinctive words shared with the record
MAX_EXTRA_TOKENS = 1        # distinctive typed words absent from the record


def name_tokens(value) -> frozenset[str]:
    """Product name -> its words, lower case, without Vietnamese diacritics."""
    return frozenset(re.findall(r"\w+", fold_diacritics(name_key(value))))


def app_query(fields: dict, corrections: dict | None, confirmations: dict | None, source: str,
              dataset_version: str = "") -> dict:
    """Build a private query from OCR/manual inputs and explicit confirmations.

    identity_verified / batch_verified: only a real bool True counts. scope_verified is always False here: scope
    comes only from confirmations["scope"] bound to `dataset_version` (`scope_answer`, contract section 4.8)."""
    query = to_query(fields, corrections, False)
    for field in ("responsible_company", "geographic_scope"):
        if corrections and field in corrections:
            query[field] = text(corrections[field])
    query.update({k: (confirmations or {}).get(k) is True for k in CONFIRMATION_KEYS})
    query["scope_verified"] = False
    query["scope_answer"] = bound_scope_answer(confirmations, dataset_version)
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

    def __init__(self, clean, review, supplement):
        super().__init__(clean, review, supplement)
        self._tokens = {k: name_tokens(k) for k in {r["product_key"] for r in self.all}}
        df = Counter(t for tokens in self._tokens.values() for t in tokens)
        limit = GENERIC_TOKEN_SHARE * len(self._tokens)
        self._generic = frozenset(t for t, count in df.items() if count > limit)

    def _name_near(self, typed: str, key: str) -> bool:
        """Typed name near a record name (key = product_key): ratio >= NAME_RATIO as typed or without
        diacritics, or, on distinctive words (generic ones such as category or frequent brand removed), at least
        MIN_SHARED_TOKENS shared and either the typed words all in the record (words left out) or the record
        words all typed plus at most MAX_EXTRA_TOKENS more (words added). A word swapped for another
        ("NUTRIQUEEN KIDS" vs "NUTRIQUEEN HEALTH") is a sibling product, not near."""
        if similarity(typed, key) >= NAME_RATIO:
            return True
        if similarity(fold_diacritics(typed), fold_diacritics(key)) >= NAME_RATIO:
            return True
        mine = name_tokens(typed) - self._generic
        theirs = self._tokens.get(key, name_tokens(key)) - self._generic
        extra, missing = mine - theirs, theirs - mine
        return len(mine & theirs) >= MIN_SHARED_TOKENS and (
            not extra or not missing and len(extra) <= MAX_EXTRA_TOKENS)

    def match(self, query: dict, method: str = "M2") -> dict:
        """Normalize a copy of the app query and return the public M2 decision (contract v0.8, section 4.8)."""
        if method != "M2":
            raise ValueError("AppMatcher only implements M2")
        q = dict(query)
        for field in DATES:
            q[field] = _date(query.get(field))
        mfg, expiry = (q[field] for field in DATES)
        q["invalid_dates"] = any(text(query.get(k)) and not q[k] for k in DATES) or bool(
            mfg and expiry and mfg > expiry)
        n, b = name_key(q.get("product_name")), batch_key(q.get("batch_number"))
        candidates = self._candidates(q, n, b)

        def result(status, reason, rows=()):
            return {"method": "M2", "status": status, "reason": reason, "snapshot": SNAPSHOT,
                    "evidence": [evidence(r) for r in rows], "candidates": list(candidates),
                    "disclaimer": DISCLAIMER}

        def flag(key):
            return q.get(key) is True

        ocr = q.get("input_source") == "OCR"
        if not n:
            return result("UNCERTAIN", "MISSING_OR_UNVERIFIED_PRODUCT")
        named = [r for r in self.all if r["product_key"] == n]
        review_ids = {r["record_id"] for r in self.review}
        clean_ids = {r["record_id"] for r in self.clean}
        if q.get("product_state") not in (None, "", "AVAILABLE") or q.get("batch_state") not in (
                None, "", "AVAILABLE", "MISSING", "NOT_VISIBLE"):
            return result("UNCERTAIN", "AMBIGUOUS_INPUT")
        if q.get("market") and name_key(q["market"]) != "vn":
            return result("UNCERTAIN", "MARKET_NOT_VERIFIED")
        supp = [r for r in named if r["recall_scope"] != "SPECIFIC_BATCH"]
        guard = self._guard(q, named, supp, b, review_ids)
        if guard:
            reason, rows = guard
            return result("UNCERTAIN", reason, rows)
        if supp:
            # Only ALL_BATCHES remain here (conditional records stop in the guard and never reach MATCHED).
            if not flag("identity_verified"):
                return result("UNCERTAIN", "VERIFY_PRODUCT_AND_LOCAL_SCOPE", supp)
            if len(supp) != 1:
                return result("UNCERTAIN", "MULTIPLE_SCOPE_RECORDS", supp)
            return self._scoped(q, supp[0], "ALL_BATCHES_SCOPE_VERIFIED", result)
        if not b or q.get("batch_state") in ("MISSING", "NOT_VISIBLE"):
            return result("UNCERTAIN", "MISSING_BATCH")
        exact = [r for r in named if r["batch_key"] == b]
        if any(r["record_id"] in review_ids for r in exact):
            return result("UNCERTAIN", "SOURCE_REVIEW_REQUIRED", exact)
        hit = [r for r in exact if r["record_id"] in clean_ids]
        if hit:
            compatible = [r for r in hit if not self._conflicts(q, r)]
            if not compatible:
                return result("UNCERTAIN", "ATTRIBUTE_CONFLICT", hit)
            if len(compatible) > 1:
                return result("UNCERTAIN", "MULTIPLE_EXACT_RECORDS", compatible)
            # Name and lot first (the user confirms what was read), then the scope of the one shown record.
            if ocr and not (flag("identity_verified") and flag("batch_verified")):
                return result("UNCERTAIN", "VERIFY_OCR_IDENTITY_AND_BATCH", compatible)
            return self._scoped(q, compatible[0], "EXACT_IDENTITY_BATCH_SCOPE", result)
        # No qualifying exact record. Relevant near candidates (same or near product) always win over a verified
        # absence: confirming the characters read does not mean "ignore similar recall records".
        if any(self._relevant(n, c) or self._same_lot_longer_name(n, b, c) for c in candidates):
            return result("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
        if named and flag("identity_verified") and flag("batch_verified"):
            return result("NOT_MATCHED", "VERIFIED_LOT_ABSENT_FROM_SNAPSHOT")
        if candidates:
            return result("UNCERTAIN", "NEAR_CANDIDATES_VERIFY")
        if ocr and not (flag("identity_verified") and flag("batch_verified")):
            return result("UNCERTAIN", "VERIFY_OCR_FIELDS")
        return result("NOT_MATCHED", "NO_EXACT_RECORD_IN_SNAPSHOT")

    @staticmethod
    def _scoped(q, row, matched_reason, result):
        """Scope step for the one record shown: ask, or apply the user's answer bound to this record only."""
        answer = q.get("scope_answer") or {}
        if answer.get("record_id") != row["record_id"]:
            return result("UNCERTAIN", "VERIFY_NOTICE_SCOPE", [row])
        if answer.get("answer") == "APPLIES":
            return result("MATCHED", matched_reason, [row])
        if answer.get("answer") == "NOT_APPLICABLE":
            return result("UNCERTAIN", "SCOPE_NOT_APPLICABLE", [row])
        return result("UNCERTAIN", "SCOPE_UNDETERMINED", [row])

    def _relevant(self, n: str, candidate: dict) -> bool:
        """A candidate of the same or a near product (not a different product that only shares the lot)."""
        key = name_key(candidate.get("product_name"))
        return bool(n) and (key == n or self._name_near(n, key))

    @staticmethod
    def _same_lot_longer_name(n: str, b: str, candidate: dict) -> bool:
        """The record carries exactly the typed lot, under a name containing every typed word (with or without
        diacritics): the user may have typed only part of the name ("HAGASCONE" for "HAGASCONE FORTE").
        Such a record is never a verified absence (review 11/12, KI-07 probe VN-VP066)."""
        if not n or not b or batch_key(candidate.get("batch_number")).casefold() != b.casefold():
            return False
        key = name_key(candidate.get("product_name"))
        return name_tokens(fold_diacritics(n)) <= name_tokens(fold_diacritics(key))

    def _candidates(self, q, n, b):
        names = [n] if n else [name_key(x) for x in q.get("suggested_product_names", []) if name_key(x)]
        max_distance = 1                        # one edit, confirmed or not (v0.8)
        shape = lot_shape(b) if b else ""

        @lru_cache(maxsize=None)
        def name_score(key):
            return max((similarity(name, key) for name in names), default=0.)

        @lru_cache(maxsize=None)
        def name_near(key):
            return any(self._name_near(name, key) for name in names)

        @lru_cache(maxsize=None)
        def distance(key):
            """Edit distance on upper case; None when either lot is empty."""
            if not b or not key:
                return None
            return edit_distance(b.upper(), key.upper())

        @lru_cache(maxsize=None)
        def lot_near(key):
            """None: no lot to compare; True/False: the record lot counts as near the typed lot."""
            bd = distance(key)
            if bd is None:
                return None
            return bd <= max_distance or bool(shape) and lot_shape(key) == shape

        ranked = []
        # validate_dataset guarantees unique record_id across the three groups.
        # A single pass unions both retrieval predicates before ranking and truncation.
        for row in self.all:
            lot, key = row["batch_key"], row["product_key"]
            bd = distance(lot)
            near = lot_near(lot)
            exact_name = bool(n and n == key)
            if near is False:
                continue
            ns = name_score(key)
            # A record with a lot must have a near lot (checked above); a record without a lot (all batches,
            # conditional) applies whatever lot was typed, so the name alone decides (v0.7).
            by_name = exact_name or name_near(key)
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
