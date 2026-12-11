from __future__ import annotations

import io

from django import forms
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from .messages import DATE_FIELDS, display_value
from .services import FIELDS, UploadedImage, max_image_bytes, max_images

# MPO: định dạng JPEG đa khung của nhiều điện thoại (Samsung, iPhone chế độ chân dung).
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}
IDENTITY_FIELDS = ("product_name", "batch_number")


# --------------------------------------------------------------------------- Upload


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    """1–N ảnh (``RECALLLENS_MAX_IMAGES``), mỗi ảnh ≤ ``RECALLLENS_MAX_IMAGE_MB``; loại file kiểm tra bằng
    nội dung (Pillow), không tin phần mở rộng. Trả ``list[UploadedImage]``."""

    default_error_messages = {
        **forms.FileField.default_error_messages,
        "required": "Hãy chụp hoặc chọn ít nhất 1 ảnh.",
        "too_many": "Chỉ được gửi tối đa %(max)s ảnh của cùng một sản phẩm.",
        "too_large": "Ảnh «%(name)s» lớn hơn %(mb)s MB.",
        "bad_type": "Tệp «%(name)s» không phải ảnh JPEG/PNG/WEBP hợp lệ.",
    }

    def __init__(self, *args, max_files: int | None = None, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        self.max_files = max_files  # None: theo RECALLLENS_MAX_IMAGES tại thời điểm kiểm tra
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = [f for f in (data if isinstance(data, (list, tuple)) else [data]) if f]
        if not files:
            raise ValidationError(self.error_messages["required"], code="required")
        limit = self.max_files if self.max_files is not None else max_images()
        if len(files) > limit:
            raise ValidationError(self.error_messages["too_many"], code="too_many", params={"max": limit})
        images = []
        for f in files:
            super().clean(f, initial)  # tệp rỗng, tên quá dài...
            if f.size > max_image_bytes():
                raise ValidationError(self.error_messages["too_large"], code="too_large",
                                      params={"name": f.name, "mb": max_image_bytes() // (1024 * 1024)})
            images.append(self._load(f))
        return images

    def _load(self, f) -> UploadedImage:
        error = ValidationError(self.error_messages["bad_type"], code="bad_type", params={"name": f.name})
        try:
            f.seek(0)
            data = f.read()
            with Image.open(io.BytesIO(data)) as probe:
                if probe.format not in ALLOWED_FORMATS:
                    raise error
                fmt = probe.format
                probe.verify()
            with Image.open(io.BytesIO(data)) as im:
                im.load()
                return UploadedImage(name=f.name, data=data, format=fmt, image=im.copy())
        except ValidationError:
            raise
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
            raise error from exc


class UploadForm(forms.Form):
    images = MultipleImageField(label="Ảnh bao bì")

    def __init__(self, *args, max_files: int | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        if max_files is not None:
            self.fields["images"].max_files = max_files
            if max_files < max_images():
                self.fields["images"].error_messages = {
                    **self.fields["images"].error_messages,
                    "too_many": "Phiên này chỉ còn được thêm %(max)s ảnh (tối đa " + str(max_images()) + " ảnh mỗi sản phẩm).",
                }


# --------------------------------------------------------------------------- Xác minh / tra cứu thủ công


def _text(value) -> str:
    if value is None:
        return ""
    return value.isoformat() if hasattr(value, "isoformat") else str(value).strip()


# Ngày hiển thị và nhập dạng dd/mm/yyyy (ô văn bản, không dùng type="date" vì trình duyệt tự đổi theo ngôn ngữ máy).
# Giá trị đi vào engine vẫn là ISO: ``_text`` trả ``date.isoformat()``.
# "%d.%m.%Y" và "%d/%m/%y" nhận chip gợi ý ngày của dòng không nhãn (hợp đồng v0.4, vd "19.06.2025", "13/08/25").
# "%d%m%Y": gõ liền 8 chữ số (27102026) trên bàn phím điện thoại.
# inputmode="text": bàn phím số của iPhone không có dấu "/"; nút lịch (verify.js) là cách chọn ngày thứ hai.
DATE_INPUT_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y", "%d/%m/%y", "%d%m%Y"]


def _date_widget() -> forms.DateInput:
    return forms.DateInput(
        attrs={"placeholder": "dd/mm/yyyy", "inputmode": "text", "autocomplete": "off", "maxlength": "10"},
        format="%d/%m/%Y",
    )


class VerificationForm(forms.Form):
    """Sửa/bổ sung trường OCR, rồi chọn một hành động (hợp đồng v0.8, mục 4.8).

    - ``action=confirm`` (ô tick "Xác nhận thông tin"): người dùng xác nhận tên và mã lô đang hiển thị.
      Chỉ trường có giá trị mới được xác nhận; không xác nhận phạm vi.
    - ``action=unconfirmed`` (ô ẩn, khi ô tick để trống): đối chiếu khi chưa xác nhận (kết quả cần xác minh).
    Ô tick không bao giờ tick sẵn; cờ không bao giờ bật khi tải trang hay chỉ vì người dùng sửa một ô.
    """

    ACTION_CONFIRM = "confirm"
    ACTION_UNCONFIRMED = "unconfirmed"

    product_name = forms.CharField(label="Tên sản phẩm", max_length=200, required=False)
    batch_number = forms.CharField(
        label="Số lô", max_length=60, required=False,
        help_text="Nhập đúng như in trên bao bì, kể cả số 0 ở đầu, dấu chấm/gạch.",
    )
    manufacture_date = forms.DateField(
        label="Ngày sản xuất (NSX)", required=False, input_formats=DATE_INPUT_FORMATS,
        widget=_date_widget(),
    )
    expiry_date = forms.DateField(
        label="Hạn sử dụng (HSD)", required=False, input_formats=DATE_INPUT_FORMATS,
        widget=_date_widget(),
    )
    package_size = forms.CharField(label="Quy cách", max_length=60, required=False)
    manufacturer = forms.CharField(label="Nhà sản xuất", max_length=200, required=False)
    action = forms.ChoiceField(
        choices=[(ACTION_CONFIRM, "Xác nhận thông tin"),
                 (ACTION_UNCONFIRMED, "Đối chiếu khi chưa xác nhận")],
        required=True, widget=forms.HiddenInput,
        error_messages={"required": "Không đọc được lựa chọn «Xác nhận thông tin». Tải lại trang rồi thử lại.",
                        "invalid_choice": "Hành động không hợp lệ."},
    )

    manual = False

    def __init__(self, *args, ocr_fields: dict | None = None, **kwargs):
        ocr_fields = ocr_fields or {}
        self.ocr_values = {k: _text((ocr_fields.get(k) or {}).get("value")) for k in FIELDS}
        # Trạng thái OCR của từng trường: giá trị OCR chỉ được đối chiếu (và chỉ xác nhận được) khi AVAILABLE.
        self.ocr_states = {k: str((ocr_fields.get(k) or {}).get("state") or "MISSING") for k in FIELDS}
        super().__init__(*args, **kwargs)
        for key in DATE_FIELDS:  # giá trị ban đầu (ISO từ engine/phiên) hiện dạng dd/mm/yyyy; chuỗi lạ giữ nguyên
            if key in self.initial:
                self.initial[key] = display_value(key, self.initial[key])
        for name, f in self.fields.items():
            css = "form-check-input" if isinstance(f, forms.BooleanField) else "form-control"
            f.widget.attrs.setdefault("class", css)
        self.fields["batch_number"].widget.attrs.update(
            {"autocapitalize": "characters", "autocomplete": "off", "spellcheck": "false"})

    def clean(self):
        cd = super().clean()
        if self.manual and not (_text(cd.get("product_name")) or _text(cd.get("batch_number"))):
            raise ValidationError("Nhập ít nhất tên sản phẩm hoặc số lô.")
        mfg, exp = cd.get("manufacture_date"), cd.get("expiry_date")
        if mfg and exp and mfg > exp:
            self.add_error("expiry_date", "HSD phải sau NSX.")
        return cd

    def corrections(self) -> dict[str, str]:
        """Chỉ các trường người dùng đã sửa hoặc nhập (khác giá trị OCR)."""
        cd = self.cleaned_data
        return {k: _text(cd.get(k)) for k in FIELDS if _text(cd.get(k)) != self.ocr_values[k]}

    def confirmations(self) -> dict:
        """Xác nhận gắn với đúng giá trị người dùng đã xem (hợp đồng v0.8, mục 4.8).

        Chỉ khi ``action=confirm``: tên/mã lô có giá trị thì được xác nhận, ô trống thì không (không gán hàng loạt).
        Kèm ``identity_value``/``batch_value`` để lần đối chiếu sau kiểm tra giá trị chưa đổi. Không có phạm vi.
        """
        cd = self.cleaned_data
        confirmed = cd.get("action") == self.ACTION_CONFIRM
        name, lot = (self._confirmable(k) for k in ("product_name", "batch_number"))
        return {"identity_verified": confirmed and bool(name), "batch_verified": confirmed and bool(lot),
                "identity_value": name if confirmed else "",
                "batch_value": lot if confirmed else ""}

    def _confirmable(self, key: str) -> str:
        """Giá trị đang hiển thị mà một lần bấm xác nhận được phép xác nhận, hoặc "".

        Rỗng/chỉ khoảng trắng: không. Giá trị người dùng nhập/sửa: có. Giá trị OCR giữ nguyên: chỉ khi trạng thái OCR
        là AVAILABLE; gợi ý mơ hồ (AMBIGUOUS, REVIEW_UNPARSED, SUGGESTED...) phải được người dùng gõ/chọn lại trước."""
        value = _text(self.cleaned_data.get(key))
        if not value:
            return ""
        if self.manual or value != self.ocr_values[key]:
            return value
        return value if self.ocr_states[key] == "AVAILABLE" else ""


class ManualLookupForm(VerificationForm):
    """Tra cứu thủ công (FR09): cùng trường và hành động xác nhận, không có giá trị OCR (input_source MANUAL)."""

    manual = True

    def __init__(self, *args, **kwargs):
        kwargs["ocr_fields"] = {}
        super().__init__(*args, **kwargs)
        # KI-12: ô tên gắn với <datalist id="product-names"> trong manual.html (HTML thuần, chỉ gợi ý).
        self.fields["product_name"].widget.attrs["list"] = "product-names"
