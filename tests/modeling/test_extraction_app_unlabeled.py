"""Contract v0.4, section 3.2: batch/date with no label anywhere -> candidates only (REVIEW_UNPARSED), never value."""
import pytest

from src.modeling.extraction import extract, extract_app


def _f(lines):
    return extract_app(lines)


def _vals(f):
    return [c["value"] for c in f["candidates"]]


def test_unlabeled_lot_is_candidate_not_value():
    f = _f(["NSX", "19.06.2025", "09 06.2027", "51700017C2 / 04:10"])   # VN_001, OCR lines as read
    b = f["batch_number"]
    assert (b["state"], b["value"], _vals(b)) == ("REVIEW_UNPARSED", "", ["51700017C2"])
    assert b["candidates"][0]["line_index"] == 3 and b["candidates"][0]["basis"] == "UNLABELED"
    # NSX comes from the adjacent-line rule (KI-10); its date is not offered again as HSD.
    # v0.5: "09 06.2027" (space and dot) is read by dates.parse_full_date and offered as HSD.
    assert _vals(f["manufacture_date"]) == ["2025-06-19"]
    e = f["expiry_date"]
    assert (e["state"], e["value"], _vals(e), e["candidates"][0]["line_index"]) == ("REVIEW_UNPARSED", "", ["2027-06-09"], 2)


def test_labelled_unparsed_date_reread_as_candidate():
    f = _f(["HSD 221120 D221", "NSX 220519 11:59"])     # VN_002 OCR lines
    assert (f["expiry_date"]["state"], f["expiry_date"]["value"]) == ("REVIEW_UNPARSED", "")
    assert _vals(f["expiry_date"]) == ["2020-11-22"] and f["expiry_date"]["candidates"][0]["basis"] == "LABEL_REPARSED"
    assert _vals(f["manufacture_date"]) == ["2019-05-22"] and f["manufacture_date"]["candidates"][0]["line_index"] == 1


def test_two_unlabeled_dates_offered_to_both_fields_in_order():
    f = _f(["Dried Mango", "01/09/2025", "01/09/2026"])
    assert f["manufacture_date"]["state"] == f["expiry_date"]["state"] == "REVIEW_UNPARSED"
    assert _vals(f["manufacture_date"]) == ["2025-09-01", "2026-09-01"]   # oldest first
    assert _vals(f["expiry_date"]) == ["2026-09-01", "2025-09-01"]        # newest first
    assert f["manufacture_date"]["value"] == f["expiry_date"]["value"] == ""


def test_labelled_fields_are_untouched():
    f = _f(["Số lô: 0001", "NSX: 01/02/2026", "AB12345", "05/05/2027"])
    assert (f["batch_number"]["state"], f["batch_number"]["value"]) == ("AVAILABLE", "0001")
    assert _vals(f["batch_number"]) == ["0001"]
    assert (f["manufacture_date"]["state"], f["manufacture_date"]["value"]) == ("AVAILABLE", "2026-02-01")
    assert _vals(f["expiry_date"]) == ["2027-05-05"]     # HSD had no label: candidate only


@pytest.mark.parametrize("line", ["Net 800g", "ISO22000", "HACCP2019", "8936123456789", "0283 123456", "270725",
                                  "09:30 12345", "www.abc-123456.com", "D221", "Khối lượng tịnh: 400g"])
def test_noise_is_not_offered_as_lot(line):
    assert _f([line])["batch_number"]["candidates"] == []


def test_no_o0_swap_and_leading_zeros_kept():
    f = _f(["O725AB", "0725XY"])
    assert _vals(f["batch_number"]) == ["O725AB", "0725XY"]


def test_invalid_dates_not_offered():
    f = _f(["31/02/2026", "10-01-202€"])
    assert f["manufacture_date"]["state"] == f["expiry_date"]["state"] == "MISSING"


def test_dsc_extract_unchanged():
    f = extract(["NSX", "19.06.2025", "51700017C2"])
    assert f["batch_number"]["state"] == "MISSING" and f["batch_number"]["candidates"] == []
    assert f["expiry_date"]["state"] == "MISSING"
