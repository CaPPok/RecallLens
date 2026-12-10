"""T2.06 / KI-04: nhãn trường bị OCR Latin làm mất dấu vẫn được nhận, giá trị giữ nguyên.

Chỉ bỏ qua dấu tiếng Việt ở NHÃN; không so khớp mờ, không đổi O/0, I/1; `extract` (dùng cho báo cáo DSC)
giữ hành vi cũ.
"""

import pytest
from PIL import Image

from src.modeling import app_api
from src.modeling.extraction import extract, extract_app, fold_diacritics, restore_label_marks

# Dòng OCR thật quan sát được 10/12 (RapidOCR PP-OCRv5 Latin, ảnh nhãn tổng hợp Arial).
OBSERVED = ["Nestlé NAN OPTIPRO PLUS 2", "Só lô: 51700017C2", "NSX: 09/06/2025", "HSD: 09/06/2027",
            "Khói luęng tinh: 800g"]


def lines(*texts):
    return [{"text": t, "confidence": 0.9, "polygon": []} for t in texts]


def test_fold_keeps_length_and_index():
    for s in ["Số lô", "Đường Hà Nội", "Khói luęng tinh", "NSX: 09/06/2025"]:
        assert len(fold_diacritics(s)) == len(s)
    assert fold_diacritics("Số lô ĐƯỜNG") == "So lo DUONG"


def test_observed_ocr_batch_label_is_recognised():
    out = extract_app(lines(*OBSERVED))
    assert out["batch_number"]["state"] == "AVAILABLE"
    assert out["batch_number"]["value"] == "51700017C2"
    assert out["manufacture_date"]["value"] == "2025-06-09"
    assert out["expiry_date"]["value"] == "2027-06-09"


def test_extract_unchanged_for_dsc_reproducibility():
    """`extract` cũ vẫn bỏ sót nhãn mất dấu: kết quả DSC không đổi."""
    assert extract(lines(*OBSERVED))["batch_number"]["state"] == "MISSING"


@pytest.mark.parametrize("label", ["So lo", "SO LO", "Só lô", "Sô lo", "So lo san xuat", "Ma lo", "Mã lô"])
def test_batch_label_variants(label):
    out = extract_app(lines(f"{label}: 0725"))
    assert (out["batch_number"]["state"], out["batch_number"]["value"]) == ("AVAILABLE", "0725")


@pytest.mark.parametrize("text,key,value", [
    ("Ngay san xuat: 09/06/2025", "manufacture_date", "2025-06-09"),
    ("Han su dung: 09/06/2027", "expiry_date", "2027-06-09"),
    ("Hạn sứ dụng: 09/06/2027", "expiry_date", "2027-06-09"),
    ("Ten san pham: Sữa bột ABC", "product_name", "Sữa bột ABC"),
    ("Khoi luong tinh: 800g", "package_size", "800g"),
    ("San xuat boi: Công ty Hà Nội", "manufacturer", "Công ty Hà Nội"),
])
def test_other_labels(text, key, value):
    out = extract_app(lines(text))
    assert (out[key]["state"], out[key]["value"]) == ("AVAILABLE", value)


@pytest.mark.parametrize("value", ["O725", "0725", "I0725", "10725", "0001"])
def test_value_characters_never_changed(value):
    """Quy tắc 3 và 4: không đổi O/0, I/1, giữ số 0 đầu; giá trị là chuỗi."""
    out = extract_app(lines(f"So lo: {value}"))
    assert out["batch_number"]["raw"] == [value]
    if out["batch_number"]["state"] == "AVAILABLE":
        assert out["batch_number"]["value"] == value


@pytest.mark.parametrize("text", ["Số lượng: 12", "So luong 12 goi", "Solo 2024", "Hà Nội, Việt Nam", "Lô hàng A1"])
def test_non_labels_untouched(text):
    assert restore_label_marks(lines(text))[0]["text"] == text
    assert extract_app(lines(text))["batch_number"]["state"] == "MISSING"


def test_restore_does_not_mutate_input_and_keeps_other_keys():
    src = lines("Só lô: 0725")
    src[0]["image_index"] = 1
    out = restore_label_marks(src)
    assert src[0]["text"] == "Só lô: 0725"
    assert out[0] == {"text": "Số lô: 0725", "confidence": 0.9, "polygon": [], "image_index": 1}
    assert restore_label_marks(["So lo 0725"]) == [{"text": "Số lô 0725"}]


def test_correct_labels_give_same_fields_as_extract():
    good = lines("Tên sản phẩm: Sữa A", "Số lô: 0725", "NSX: 01/01/2025", "HSD: 01/01/2027",
                 "Khối lượng tịnh: 400g", "Nhà sản xuất: Công ty B")
    assert extract_app(good) == extract(good)


def test_extract_images_uses_restored_labels_but_returns_raw_ocr(fresh_engine_lines):
    out = app_api.extract_images([Image.new("RGB", (40, 30))])
    assert [l["text"] for l in out["ocr_lines"]] == OBSERVED  # văn bản OCR gốc cho người dùng xem
    assert out["fields"]["batch_number"]["value"] == "51700017C2"


@pytest.fixture
def fresh_engine_lines(monkeypatch):
    class Engine:
        def recognize(self, arr):
            return lines(*OBSERVED)

    monkeypatch.setattr(app_api, "_ENGINE", None)
    monkeypatch.setattr(app_api, "_create_engine", Engine)
    app_api.reset_caches()
    yield
    app_api.reset_caches()
