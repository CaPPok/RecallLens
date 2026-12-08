from __future__ import annotations

from django import forms
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

from .services import FIELDS

from .services import MAX_IMAGES

MAX_FILES = MAX_IMAGES
MAX_FILE_BYTES = 10 * 1024 * 1024
# MPO: định dạng JPEG đa khung của nhiều điện thoại (Samsung, iPhone chế độ chân dung).
ALLOWED_FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}
IDENTITY_FIELDS = ("product_name", "batch_number")


# --------------------------------------------------------------------------- Upload


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.FileField):
    """1–4 ảnh, mỗi ảnh ≤ 10 MB; loại file kiểm tra bằng nội dung (Pillow), không tin phần mở rộng."""

    default_error_messages = {
        **forms.FileField.default_error_messages,
        "required": "Hãy chụp hoặc chọn ít nhất 1 ảnh.",
        "too_many": "Chỉ được gửi tối đa %(max)s ảnh của cùng một sản phẩm.",
        "too_large": "Ảnh «%(name)s» lớn hơn 10 MB.",
        "bad_type": "Tệp «%(name)s» không phải ảnh JPEG/PNG/WEBP hợp lệ.",
    }

    def __init__(self, *args, max_files: int = MAX_FILES, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*"}))
        self.max_files = max_files
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        files = [f for f in (data if isinstance(data, (list, tuple)) else [data]) if f]
        if not files:
            raise ValidationError(self.error_messages["required"], code="required")
        if len(files) > self.max_files:
            raise ValidationError(self.error_messages["too_many"], code="too_many", params={"max": self.max_files})
        images = []
        for f in files:
            super().clean(f, initial)  # tệp rỗng, tên quá dài...
            if f.size > MAX_FILE_BYTES:
                raise ValidationError(self.error_messages["too_large"], code="too_large", params={"name": f.name})
            images.append(self._load(f))
        return images

    def _load(self, f) -> Image.Image:
        error = ValidationError(self.error_messages["bad_type"], code="bad_type", params={"name": f.name})
        try:
            f.seek(0)
            with Image.open(f) as probe:
                if probe.format not in ALLOWED_FORMATS:
                    raise error
                probe.verify()
            f.seek(0)
            with Image.open(f) as im:
                im.load()
                return im.copy()  # tách khỏi file tạm để file có thể đóng/xóa ngay
        except ValidationError:
            raise
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
            raise error from exc


class UploadForm(forms.Form):
    images = MultipleImageField(label="Ảnh bao bì")

    def __init__(self, *args, max_files: int = MAX_FILES, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["images"].max_files = max_files
        if max_files < MAX_FILES:
            self.fields["images"].error_messages = {
                **self.fields["images"].error_messages,
                "too_many": "Phiên này chỉ còn được thêm %(max)s ảnh (tối đa 4 ảnh mỗi sản phẩm).",
            }


# --------------------------------------------------------------------------- Xác minh / tra cứu thủ công


def _text(value) -> str:
    if value is None:
        return ""
    return value.isoformat() if hasattr(value, "isoformat") else str(value).strip()


class VerificationForm(forms.Form):
    """Sửa/bổ sung trường OCR. Ô xác nhận mặc định KHÔNG tick.

    Sửa hoặc nhập tên/số lô bắt buộc tick xác nhận, vì engine coi giá trị người dùng
    cung cấp là đã xác minh (``to_query`` -> identity_verified/batch_verified).
    """

    product_name = forms.CharField(label="Tên sản phẩm", max_length=200, required=False)
    batch_number = forms.CharField(
        label="Số lô", max_length=60, required=False,
        help_text="Nhập đúng như in trên bao bì, kể cả số 0 ở đầu, dấu chấm/gạch.",
    )
    manufacture_date = forms.DateField(
        label="Ngày sản xuất (NSX)", required=False, input_formats=["%Y-%m-%d", "%d/%m/%Y"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    expiry_date = forms.DateField(
        label="Hạn sử dụng (HSD)", required=False, input_formats=["%Y-%m-%d", "%d/%m/%Y"],
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    package_size = forms.CharField(label="Quy cách", max_length=60, required=False)
    manufacturer = forms.CharField(label="Nhà sản xuất", max_length=200, required=False)

    confirm_product_name = forms.BooleanField(
        label="Tôi đã đối chiếu tên sản phẩm với bao bì", required=False, initial=False)
    confirm_batch_number = forms.BooleanField(
        label="Tôi đã đối chiếu số lô với bao bì (đúng từng ký tự)", required=False, initial=False)
    confirm_scope = forms.BooleanField(
        label="Tôi đã đọc phạm vi trong văn bản thu hồi và sản phẩm của tôi thuộc phạm vi đó",
        required=False, initial=False,
        help_text="Phạm vi gồm địa bàn, đơn vị nhập khẩu/chịu trách nhiệm. Chưa đọc văn bản thì để trống; "
                  "trang kết quả sẽ hiện văn bản để bạn đọc.",
    )

    manual = False

    def __init__(self, *args, ocr_fields: dict | None = None, **kwargs):
        ocr_fields = ocr_fields or {}
        self.ocr_values = {k: _text((ocr_fields.get(k) or {}).get("value")) for k in FIELDS}
        super().__init__(*args, **kwargs)
        for name, f in self.fields.items():
            css = "form-check-input" if isinstance(f, forms.BooleanField) else "form-control"
            f.widget.attrs.setdefault("class", css)
        self.fields["batch_number"].widget.attrs.update(
            {"autocapitalize": "characters", "autocomplete": "off", "spellcheck": "false"})

    def clean(self):
        cd = super().clean()
        for k in IDENTITY_FIELDS:
            value, confirmed = _text(cd.get(k)), cd.get(f"confirm_{k}")
            label = self.fields[k].label.lower()
            if confirmed and not value:
                self.add_error(f"confirm_{k}", f"Không thể xác nhận khi {label} đang trống.")
            elif value and value != self.ocr_values[k] and not confirmed:
                self.add_error(f"confirm_{k}", f"Bạn đã nhập/sửa {label}: hãy tick xác nhận đã đối chiếu với bao bì.")
        if self.manual and not (_text(cd.get("product_name")) or _text(cd.get("batch_number"))):
            raise ValidationError("Nhập ít nhất tên sản phẩm hoặc số lô.")
        mfg, exp = cd.get("manufacture_date"), cd.get("expiry_date")
        if mfg and exp and mfg > exp:
            self.add_error("expiry_date", "HSD phải sau NSX.")
        return cd

    def corrections(self) -> dict[str, str]:
        """Giá trị người dùng cung cấp (khác OCR) hoặc xác nhận (tên/số lô). Dùng cho ``to_query``."""
        cd = self.cleaned_data
        out = {}
        for k in FIELDS:
            value = _text(cd.get(k))
            if value != self.ocr_values[k] or (k in IDENTITY_FIELDS and value and cd.get(f"confirm_{k}")):
                out[k] = value
        return out

    def scope_verified(self) -> bool:
        return bool(self.cleaned_data.get("confirm_scope"))


class ManualLookupForm(VerificationForm):
    """Tra cứu thủ công (FR09): cùng trường và quy tắc xác nhận, không có giá trị OCR."""

    manual = True

    def __init__(self, *args, **kwargs):
        kwargs["ocr_fields"] = {}
        super().__init__(*args, **kwargs)
