"""extract_app: gộp hộp OCR cùng hàng (KI-09). OCR thật tách "Số lô: 51240017A1" thành ba hộp."""

from src.modeling.extraction import extract, extract_app


def box(x0, y0, x1, y1, text, image_index=0):
    return {"text": text, "confidence": .9, "image_index": image_index,
            "polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


SPLIT_LOT = [box(40, 30, 110, 80, "Só"), box(125, 32, 190, 78, "lô:"), box(205, 32, 520, 78, "51240017A1")]


def test_label_split_over_boxes_on_one_row_is_found():
    f = extract_app(SPLIT_LOT)["batch_number"]
    assert (f["state"], f["value"]) == ("AVAILABLE", "51240017A1")
    assert f["candidates"][0]["line_index"] == 2  # chỉ vào hộp chứa giá trị trong ocr_lines gốc


def test_dsc_extract_is_unchanged():
    assert extract(SPLIT_LOT)["batch_number"]["state"] == "MISSING"


def test_stacked_label_and_split_value_row_give_candidate_only():
    lines = [box(40, 30, 140, 80, "HSD"), box(40, 120, 120, 170, "27"), box(140, 120, 260, 170, "06 27")]
    f = extract_app(lines)["expiry_date"]
    assert (f["state"], f["value"]) == ("REVIEW_UNPARSED", "")
    assert [c["value"] for c in f["candidates"]] == ["2027-06-27"]
    assert f["candidates"][0]["line_index"] in (1, 2)


def test_boxes_of_other_images_or_rows_or_without_polygon_are_not_joined():
    other_image = [box(0, 0, 120, 40, "LOT:"), box(130, 0, 330, 40, "0725A", image_index=1)]
    assert extract_app(other_image)["batch_number"]["value"] == ""
    left_of_previous = [box(300, 0, 420, 40, "LOT:"), box(0, 0, 200, 40, "0725A")]
    assert extract_app(left_of_previous)["batch_number"]["value"] == ""
    assert extract_app(["Só", "lô:", "51240017A1"])["batch_number"]["value"] == ""


def test_leading_zeros_and_value_text_kept():
    lines = [box(0, 0, 160, 40, "So lo:"), box(170, 0, 260, 40, "0001")]
    assert extract_app(lines)["batch_number"]["value"] == "0001"
