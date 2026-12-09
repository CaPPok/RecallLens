# scanner: Kiểm tra sản phẩm bằng ảnh bao bì (TV4)

Django app cho luồng FR02–FR09 và các trang công khai đi kèm:
- trang chủ
- tải/chụp ảnh → OCR → xác minh/bổ sung (có khung OCR trên ảnh) → đối chiếu M2 → kết quả có nguồn
- tra cứu thủ công
- danh mục thu hồi (tìm kiếm, lọc, chi tiết)

## Tích hợp vào project (skeleton của TV3 đã có trên main)

```python
# app/config/settings.py
INSTALLED_APPS = [..., "django.contrib.sessions", "django.contrib.staticfiles", "scanner"]
MIDDLEWARE = [..., "django.contrib.sessions.middleware.SessionMiddleware", ...,
              "django.middleware.csrf.CsrfViewMiddleware", ...]

# app/config/urls.py
path("", include("scanner.urls")),
```

Các thiết lập Django thông thường mà app này dựa vào (thêm nếu settings chưa có):

```python
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]   # app/templates/base.html
TEMPLATES[0]["APP_DIRS"] = True
STATICFILES_DIRS = [BASE_DIR / "static"]          # app/static/common/
```

- `BASE_DIR` là thư mục `app/`.
- `scanner/services.py` tự thêm thư mục gốc repo vào `sys.path` để import `src`.
- **Session là bắt buộc.** Mỗi lượt quét chỉ phiên đã tạo ra nó mới xem được: trang xác minh, kết quả, chụp thêm và ảnh xem trước. Thiếu `SessionMiddleware` thì view raise `ImproperlyConfigured`.
- Backend session nào cũng dùng được. Dev/test dùng `signed_cookies`; DB session cần `migrate`.

Thiết lập tùy chọn:

| Setting | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `RECALLLENS_DATA_DIR` | `<repo>/data/processed` | Thư mục 3 CSV clean/review/supplement |
| `RECALLLENS_OCR_VARIANT` | `"original"` | Biến thể ảnh cho OCR. TV2 chọn theo `artifacts/metrics/ocr_smoke_10/summary.json` |
| `RECALLLENS_SCAN_TTL` | `1800` | Số giây giữ lượt quét, gồm dòng OCR, trường và ảnh xem trước |
| `CACHES["default"]` | LocMem | Nơi giữ lượt quét. Chạy nhiều worker/process thì cần cache chung (DB/file/Redis), xem lưu ý bên dưới |

### URL

| Tên | Đường dẫn | Trang |
| --- | --- | --- |
| `scanner:home` | `/` | Trang chủ: nút lớn, 3 bước chụp, thống kê dữ liệu, lưu ý |
| `scanner:upload` | `/scan/` | Chụp/tải 1–4 ảnh |
| `scanner:verify` | `/scan/review/<review_id>/` | Xác minh: ảnh + khung OCR, chọn mã lô gần giống, sửa/bổ sung trường |
| `scanner:result` | `/scan/result/<review_id>/` | Kết quả MATCHED / NOT_MATCHED / UNCERTAIN |
| `scanner:add_images` | `/scan/review/<review_id>/add/` | Chụp thêm mặt có số lô (tổng tối đa 4 ảnh) |
| `scanner:preview` | `/scan/review/<review_id>/image/<0-3>.jpg` | Ảnh xem trước (chỉ phiên sở hữu, `Cache-Control: no-store`) |
| `scanner:manual` | `/lookup/` | Tra cứu thủ công (FR09) |
| `scanner:recall_list` | `/catalog/` | Danh mục thu hồi: tìm theo tên/số lô/số văn bản; lọc nhóm, phạm vi, cơ quan; 20 hồ sơ/trang |
| `scanner:recall_detail` | `/catalog/<record_id>/` | Chi tiết hồ sơ, nguồn, hồ sơ cùng tên/cùng lô |

`review_id` là mã ngẫu nhiên 32 ký tự hex của một lượt quét. `config/urls.py` mount `scanner.urls` ở gốc `/`.

Navbar trong `base.html` trỏ tới: `scanner:home`, `scanner:upload`, `scanner:manual`, `scanner:recall_list` và `research:index` (TV1). Mục nào chưa có route thì hiện dạng vô hiệu, trang không lỗi.

### Layout chung (`app/templates/base.html`)

- **Block để kế thừa:** `title`, `favicon`, `styles`, `extra_head`, `body_class`, `navbar`, `page_header`, `content`, `footer`, `scripts`, `extra_js`.
- **Mục đang xem:** view truyền `nav_active` = `home | scan | lookup | recalls | research` để tô mục đó trên navbar.
- **Footer:** lấy ngày snapshot và disclaimer qua `{% load scanner_tags %}` (`snapshot_label`, `site_disclaimer`).
- **Màu, font, khoảng cách:** là biến CSS `--rl-*` trong `app/static/common/css/tokens.css` (nạp trước `app.css`).
- **Bootstrap 5.3.3** đặt cục bộ ở `app/static/common/vendor/bootstrap/` (MIT, kèm `LICENSE`), không dùng CDN nên demo chạy offline.
- **Banner "DỮ LIỆU MÔ PHỎNG"** hiện trên mọi trang khi `RECALLLENS_ENGINE=mock` (thẻ `{% mock_engine %}` trong `scanner_tags`).
- **Thẻ trạng thái:** dùng class `rl-status rl-status--matched | --not-matched | --uncertain | --error`.
- **Hàm JS chung:** `window.RecallLens.fillField(input, value, confirmId)` nằm trong `app/static/common/js/app.js`.

## Chạy thử

Chạy từ thư mục gốc repo, sau `pip install -r requirements.txt`:

```bash
python app/manage.py migrate        # bảng session và recalls
python app/manage.py runserver      # http://127.0.0.1:8000/
python -m pytest tests/scanner -q
```

- Test scanner chạy trên `config.settings` (qua `pytest.ini`) với `RECALLLENS_ENGINE=mock`, nên trang nào cũng có banner mô phỏng.
- Nếu chưa cài `rapidocr`/`onnxruntime`, trang upload báo "Lỗi kỹ thuật" (trạng thái ERROR). Tra cứu thủ công và danh mục vẫn chạy.
- Kịch bản demo: `docs/DEMO_SCRIPT.md`.

## Thiết kế

- **`services.py`** là nơi duy nhất import `src`. Engine OCR (`RapidEngine("cpu")`), dữ liệu và `RecallMatcher` được khởi tạo một lần mỗi process.
- **OCR từng ảnh:**
  - App gọi `recognize_image(engine, image, variant)` cho từng ảnh, cùng các bước như `analyze_images`, để biết dòng nào thuộc ảnh nào (`image_index`) và đo thời gian.
  - Sau đó `extract(lines)` chạy trên toàn bộ dòng.
  - Polygon nằm trong hệ tọa độ của ảnh đã xoay theo EXIF (với variant `original`), nên SVG overlay dùng `viewBox` bằng kích thước đó.
- **Chụp thêm ảnh:** chỉ OCR ảnh mới. Dòng mới được nối với `image_index` tiếp theo, rồi `extract` chạy lại trên toàn bộ dòng. Giá trị người dùng đã sửa (`corrections`) và lựa chọn phạm vi được giữ, sau đó đối chiếu lại.
- **Lỗi kỹ thuật:**
  - Thiếu OCR, OCR lỗi, hoặc thiếu/hỏng CSV sẽ raise `EngineUnavailableError` / `ProcessingError` / `DataUnavailableError`.
  - View hiện thẻ ERROR màu xám với HTTP 503/500.
  - Lỗi kỹ thuật không bao giờ được trả về dưới dạng NOT_MATCHED.
- **Không OCR lại:**
  - Kết quả OCR (dòng chữ + fields) được giữ trong cache theo id ngẫu nhiên.
  - Mỗi lần sửa/xác nhận chỉ gọi `to_query` + `matcher.match(query, "M2")`.
- **Ảnh:**
  - Không lưu ảnh gốc. Chỉ giữ bản xem trước JPEG (cạnh dài ≤ 1280 px, đã xoay theo EXIF) trong cùng mục cache, hết hạn theo `RECALLLENS_SCAN_TTL`.
  - Một lượt quét 4 ảnh có thể chiếm vài trăm KB. Memcached mặc định giới hạn 1 MB mỗi mục, nên dùng Redis/DB/file cache hoặc tăng giới hạn.
- **Xác nhận:**
  - 3 ô xác nhận (tên, số lô, phạm vi) luôn hiện chưa tick, kể cả khi quay lại sửa.
  - Engine coi giá trị người dùng gửi qua `corrections` là đã xác minh. Vì vậy, khi sửa/nhập tên hoặc số lô, form bắt buộc tick xác nhận tương ứng.
  - Điền nhanh (chạm khung OCR hoặc chọn mã lô gần giống) chỉ điền giá trị và cuộn tới ô xác nhận. Nếu ô đó đang tick thì bỏ tick. Không bao giờ tự gửi form.
- **Mã lô gần giống:** khi UNCERTAIN có hồ sơ ứng viên, trang xác minh hỏi "Mã lô trên hộp là X hay Y?". Ký tự khác nhau được tô nổi bằng `char_diff` trong `presentation.py`.
- **Ngôn từ:**
  - Mọi nhãn trạng thái, lý do, trạng thái trường và gợi ý theo trường đều nằm trong `presentation.py`.
  - NOT_MATCHED không dùng từ "an toàn".
  - Disclaimer luôn hiện trong thẻ kết quả và ở footer.
- **Danh mục:**
  - Đọc 3 CSV qua `services.recall_records()`.
  - Tìm kiếm không phân biệt hoa thường, giữ số 0 đầu.
  - Hồ sơ nhóm `review` được ghi rõ "Cần rà soát, không dùng làm căn cứ xác nhận".
- **Upload:**
  - Server kiểm tra 1–4 ảnh mỗi lượt, mỗi ảnh ≤ 10 MB.
  - Định dạng (JPEG/MPO/PNG/WEBP) được xác định bằng cách đọc nội dung qua Pillow, không dựa vào đuôi file.
  - Proxy phía trước (nếu có) cần cho phép request khoảng 45 MB.
  - HEIC chưa hỗ trợ.

## Còn chờ

- **TV3:** `load_recall_dataset()`. Cần thay `_read_recall_dataset()` và phần đọc danh mục trong `services.py` (đã có TODO).
- **TV1:** route `research` cho mục Nghiên cứu trên navbar.
- **OCR thật:** ảnh thật qua OCR thật chưa được chạy trên giao diện. Toàn bộ test dùng engine giả.
