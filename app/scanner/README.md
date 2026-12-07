# scanner: Kiểm tra sản phẩm bằng ảnh bao bì (TV4)

Django app cho luồng FR02–FR09: tải/chụp ảnh → OCR → xác minh/bổ sung → đối chiếu M2 → kết quả có nguồn, và tra cứu thủ công.

## Tích hợp vào project của TV3

Chỉ cần 2 dòng:

```python
# app/config/settings.py
INSTALLED_APPS = [..., "scanner"]

# app/config/urls.py
path("", include("scanner.urls")),
```

Các thiết lập Django thông thường mà app này dựa vào (nếu settings chưa có):

```python
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]   # app/templates/base.html
TEMPLATES[0]["APP_DIRS"] = True
STATICFILES_DIRS = [BASE_DIR / "static"]          # app/static/common/
# INSTALLED_APPS cần "django.contrib.staticfiles"; MIDDLEWARE cần CsrfViewMiddleware.
```

(`BASE_DIR` = thư mục `app/`.) `scanner/services.py` tự thêm thư mục gốc repo vào `sys.path` để import `src`.

Thiết lập tùy chọn:

| Setting | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `RECALLLENS_DATA_DIR` | `<repo>/data/processed` | Thư mục 3 CSV clean/review/supplement |
| `RECALLLENS_OCR_VARIANT` | `"original"` | Biến thể ảnh cho OCR (TV2 chọn: `artifacts/metrics/ocr_smoke_10/summary.json`) |
| `RECALLLENS_SCAN_TTL` | `1800` | Số giây giữ kết quả OCR tạm |
| `CACHES["default"]` | LocMem | Nơi giữ kết quả OCR tạm. Chạy nhiều worker/process thì dùng cache chung (DB/file/Redis) |

### URL

| Tên | Đường dẫn | Trang |
| --- | --- | --- |
| `scanner:upload` | `/kiem-tra/` | Chụp/tải 1–4 ảnh |
| `scanner:verify` | `/kiem-tra/<id>/xac-minh/` | Xác minh, sửa, bổ sung trường |
| `scanner:result` | `/kiem-tra/<id>/ket-qua/` | Kết quả MATCHED / NOT_MATCHED / UNCERTAIN |
| `scanner:manual` | `/tra-cuu/` | Tra cứu thủ công (FR09) |

App không chiếm `/`. Navbar trong `base.html` tự nối tới các route tên `home`, `recalls`, `research` khi TV1/TV3 tạo; chưa có thì hiện link vô hiệu, trang không lỗi.

### Layout chung (`app/templates/base.html`)

Block để kế thừa: `title`, `favicon`, `styles`, `extra_head`, `body_class`, `navbar`, `page_header`, `content`, `footer`, `scripts`, `extra_js`. View truyền `nav_active` = `home | scan | lookup | recalls | research` để tô mục đang xem. Footer lấy ngày snapshot và disclaimer qua `{% load scanner_tags %}` (`snapshot_label`, `site_disclaimer`). Màu, font, khoảng cách là biến CSS `--rl-*` trong `app/static/common/css/app.css`; thẻ trạng thái dùng class `rl-status rl-status--matched | --not-matched | --uncertain | --error`.

## Chạy thử khi chưa có skeleton của TV3

Chạy từ thư mục gốc repo:

```bash
python -m pip install "Django>=5.2,<7"
python -m django runserver --settings=tests.scanner.settings_dev
# hoặc: django-admin runserver --settings=tests.scanner.settings_dev --pythonpath=.
python -m pytest -q tests/scanner
```

Mở http://127.0.0.1:8000/kiem-tra/. Chỉ truyền **một** `--pythonpath`: `django-admin` chỉ giữ giá trị cuối cùng. `settings_dev` tự thêm `app/` vào path. Nếu chưa cài `rapidocr`/`onnxruntime`, trang upload báo "Lỗi kỹ thuật" (trạng thái ERROR); tra cứu thủ công vẫn chạy.

`tests/scanner/settings_dev.py` chỉ dùng cho test và xem trước, không dùng để triển khai.

## Thiết kế

- **`services.py`** là nơi duy nhất import `src`. Engine OCR (`RapidEngine("cpu")`), dữ liệu và `RecallMatcher` được khởi tạo một lần mỗi process.
- **Lỗi kỹ thuật** (thiếu OCR, OCR lỗi, thiếu/hỏng CSV) raise `EngineUnavailableError` / `ProcessingError` / `DataUnavailableError`. View hiện thẻ ERROR màu xám với HTTP 503/500. Lỗi kỹ thuật không bao giờ được trả về dưới dạng NOT_MATCHED.
- **Không OCR lại:** sau lần đầu, kết quả OCR (dòng chữ + fields) được giữ trong cache theo id ngẫu nhiên. Mỗi lần sửa/xác nhận chỉ gọi `to_query` + `matcher.match(query, "M2")`. Ảnh không được lưu; file upload tạm được đóng (Django xóa file tạm) ngay sau khi xử lý.
- **Xác nhận:** 3 ô xác nhận (tên, số lô, phạm vi) luôn hiện chưa tick. Engine coi giá trị người dùng gửi qua `corrections` là đã xác minh (`identity_verified`/`batch_verified`), nên khi sửa/nhập tên hoặc số lô, form bắt buộc phải tick xác nhận tương ứng.
- **Ngôn từ:** mọi nhãn trạng thái, lý do, trạng thái trường đều nằm trong `presentation.py`. NOT_MATCHED không dùng từ "an toàn". Disclaimer luôn hiện trong thẻ kết quả và ở footer.
- **Upload:** server kiểm tra 1–4 ảnh, mỗi ảnh ≤ 10 MB. Định dạng (JPEG/MPO/PNG/WEBP) được xác định bằng cách đọc nội dung qua Pillow, không dựa vào đuôi file. Proxy phía trước (nếu có) cần cho phép request khoảng 45 MB. HEIC chưa hỗ trợ.

## Còn chờ

- TV3: `load_recall_dataset()`; thay `_read_recall_dataset()` trong `services.py` (đã có TODO).
- Ảnh thật qua OCR thật chưa được chạy trên giao diện; toàn bộ test dùng engine giả.
