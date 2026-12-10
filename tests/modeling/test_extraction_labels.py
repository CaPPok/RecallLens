"""Trích xuất theo nhãn: nhãn mất dấu (KI-09) và nhãn đứng riêng một dòng (KI-10, hợp đồng v0.4 mục 3.2)."""

import pytest

from src.modeling.extraction import extract, to_query


@pytest.mark.parametrize("line", ["Số lô: 51240017A1", "Só lô: 51240017A1", "So lo: 51240017A1",
                                  "SÔ LÔ 51240017A1", "Mã lô: 51240017A1", "Ma lo: 51240017A1"])
def test_lot_label_matches_with_or_without_diacritics(line):
    f = extract([line])["batch_number"]
    assert (f["state"], f["value"]) == ("AVAILABLE", "51240017A1")


def test_folding_keeps_values_from_original_text_and_leading_zeros():
    out = extract(["Tên sản phẩm: Sữa Đặc Ông Thọ", "So lo: 0001"])
    assert out["product_name"]["value"] == "Sữa Đặc Ông Thọ"
    assert out["batch_number"]["value"] == "0001"


def test_words_starting_like_labels_are_not_labels():
    assert extract(["Số lượng: 12"])["batch_number"]["state"] == "MISSING"


def test_label_alone_gives_review_unparsed_with_next_line_candidate_never_a_value():
    out = extract(["NSX", "27 10 26 B2 16:30", "HSD", "27 06 27", "Mã lô", "0725"])
    for key, value, index in (("manufacture_date", "2026-10-27", 1), ("expiry_date", "2027-06-27", 3),
                              ("batch_number", "0725", 5)):
        f = out[key]
        assert f["state"] == "REVIEW_UNPARSED" and f["value"] == ""
        assert [(c["value"], c["line_index"]) for c in f["candidates"]] == [(value, index)]
    q = to_query(out)  # chưa xác nhận: ứng viên dòng sau không bao giờ vào query
    assert q["batch_number"] == q["manufacture_date"] == q["expiry_date"] == ""


def test_label_alone_without_usable_next_line_has_no_candidates():
    out = extract([{"text": "Số lô", "image_index": 0}, {"text": "0725", "image_index": 1},  # khác ảnh
                   {"text": "HSD", "image_index": 1}, {"text": "LOT 0725", "image_index": 1}])  # dòng sau có nhãn
    assert out["expiry_date"]["state"] == "REVIEW_UNPARSED" and out["expiry_date"]["candidates"] == []
    assert extract(["Số lô", "xem trên nắp"])["batch_number"] == {
        "value": "", "state": "REVIEW_UNPARSED", "raw": [], "candidates": [], "source": "OCR"}


def test_label_alone_does_not_override_a_labelled_value():
    f = extract(["Số lô", "AAAA", "LOT: 0725"])["batch_number"]
    assert (f["state"], f["value"]) == ("AVAILABLE", "0725")


def test_date_lines_and_candidate_lines_are_not_name_suggestions():
    out = extract(["MÌ HẢO HẢO", "NSX", "27 10 26 B2 16:30", "HSD", "27 06 27"])
    assert out["product_name"]["suggestions"] == ["MÌ HẢO HẢO"]


def box(x0, y0, x1, y1, text, image_index=0):
    return {"text": text, "confidence": .9, "image_index": image_index,
            "polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


def test_boxes_split_on_one_printed_row_are_joined():
    """OCR thật (RapidOCR) tách "Số lô: 51240017A1" thành ba hộp trên cùng một hàng."""
    lines = [box(40, 30, 110, 80, "Só"), box(125, 32, 190, 78, "lô:"), box(205, 32, 520, 78, "51240017A1")]
    f = extract(lines)["batch_number"]
    assert (f["state"], f["value"], f["candidates"][0]["line_index"]) == ("AVAILABLE", "51240017A1", 2)


def test_value_falls_back_to_its_first_box_when_row_has_unrelated_text():
    lines = [box(0, 0, 120, 40, "LOT:"), box(130, 0, 330, 40, "0725A"), box(600, 2, 900, 38, "Made in Vietnam")]
    assert extract(lines)["batch_number"]["value"] == "0725A"


def test_stacked_rows_and_other_images_are_not_joined():
    lines = [box(40, 30, 140, 80, "HSD"), box(40, 120, 120, 170, "27"), box(140, 120, 260, 170, "06 27")]
    f = extract(lines)["expiry_date"]
    assert (f["state"], f["value"]) == ("REVIEW_UNPARSED", "")
    assert [(c["value"], c["line_index"]) for c in f["candidates"]] == [("2027-06-27", 1)]
    other = [box(0, 0, 120, 40, "LOT:"), box(130, 0, 330, 40, "0725A", image_index=1)]
    assert extract(other)["batch_number"]["value"] == ""
