"""T2.06 / KI-10 on the app path (`extract_app`): label alone on its line, name suggestions.

A value on the next line is only a candidate (OCR line order is not guaranteed); `extract` (DSC) is unchanged.
"""
import pytest

from src.modeling.extraction import extract, extract_app, to_query


def lines(*texts):
    return [{"text": t, "confidence": 0.9, "polygon": []} for t in texts]


def test_adjacent_value_is_candidate_only():
    out = extract_app(lines("NSX", "27/06/2026", "HSD", "27/06/2027"))
    for k, iso, idx in (("manufacture_date", "2026-06-27", 1), ("expiry_date", "2027-06-27", 3)):
        assert (out[k]["state"], out[k]["value"]) == ("REVIEW_UNPARSED", "")
        assert out[k]["candidates"] == [{"value": iso, "confidence": 0.9, "line_index": idx}]
    q = to_query(out)
    assert q["manufacture_date"] == "" and q["expiry_date"] == ""   # never fed to matching


def test_extract_keeps_dsc_behaviour_for_lone_labels():
    out = extract(lines("NSX", "27/06/2026"))
    assert out["manufacture_date"]["state"] == "MISSING" and out["manufacture_date"]["candidates"] == []


def test_lone_label_with_unparsable_or_labelled_next_line():
    out = extract_app(lines("NSX", "HSD: 27/06/2027"))
    assert out["manufacture_date"]["state"] == "REVIEW_UNPARSED" and out["manufacture_date"]["candidates"] == []
    assert out["expiry_date"]["value"] == "2027-06-27"
    out = extract_app(lines("Số lô"))                      # last line: no next line
    assert out["batch_number"]["state"] == "REVIEW_UNPARSED" and out["batch_number"]["candidates"] == []


def test_lone_label_ignored_when_field_has_a_value_elsewhere():
    out = extract_app(lines("NSX", "27/06/2026", "NSX: 01/01/2026"))
    assert (out["manufacture_date"]["state"], out["manufacture_date"]["value"]) == ("AVAILABLE", "2026-01-01")


def test_adjacent_batch_needs_digit_and_keeps_characters():
    assert extract_app(lines("Số lô", "ABCDEF"))["batch_number"]["candidates"] == []
    out = extract_app(lines("Só lô", "O725"))["batch_number"]   # damaged label (KI-04) + split line
    assert out["value"] == "" and [c["value"] for c in out["candidates"]] == ["O725"]   # no O/0 change


def test_name_suggestions_skip_dates_times_symbols():
    texts = ["27 10 26 B2 16:30", '"SG"', "12/34", "MÌ HẢO HẢO"]
    assert extract_app(lines(*texts))["product_name"]["suggestions"] == ["MÌ HẢO HẢO"]
    assert '"SG"' in extract(lines(*texts))["product_name"]["suggestions"]   # DSC unchanged


def test_no_name_like_line_leaves_product_missing():
    out = extract_app(lines("27 10 26 B2 16:30", '"SG"'))["product_name"]
    assert (out["state"], out["suggestions"]) == ("MISSING", [])


@pytest.mark.parametrize("text", ["Đã lột vỏ 12", "LỐT 123 abc"])
def test_accented_words_are_not_the_lot_label(text):
    assert extract_app(lines(text))["batch_number"]["state"] == "MISSING"
