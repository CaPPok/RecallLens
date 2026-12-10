# scanner: Kiểm tra sản phẩm bằng ảnh bao bì (TV4)

Django app cho luồng FR02–FR09 và các trang công khai đi kèm:
- trang chủ
- tải/chụp ảnh → OCR → xác minh/bổ sung (có khung OCR trên ảnh) → đối chiếu M2 → kết quả có nguồn
- tra cứu thủ công
- danh mục thu hồi (tìm kiếm, lọc, chi tiết)

## Tích hợp vào project (skeleton của TV3 đã có trên main)

`config/settings.py` đã có `scanner`, `django.contrib.sessions`, `SessionMiddleware` và `config/urls.py` đã `include("scanner.urls")` ở gốc `/`. Chạy `python app/manage.py migrate` (bảng session, recalls).

- **Cấu hình dùng** (đều của TV3 trong settings/`.env.example`, scanner không tự thêm biến):

| Setting | Dùng cho |
| --- | --- |
| `RECALLLENS_ENGINE` | `real` (`src.modeling.app_api`) hoặc `mock` (`src.modeling.app_api_mock`, hiện banner "DỮ LIỆU MÔ PHỎNG") |
| `RECALLLENS_DATASET` | `db` (`recalls.repository.load_recall_dataset`) hoặc `csv` (`src.modeling.csv_dataset`; mock dùng `MOCK_DATASET` khi chưa có module này) |
| `RECALLLENS_MAX_IMAGES`, `RECALLLENS_MAX_IMAGE_MB` | Giới hạn upload, kiểm tra ở cả client và server |
| `RECALLLENS_TMP_DIR` | Ảnh tạm của review: `<TMP_DIR>/<review_id>/` |
| `RECALLLENS_UPLOAD_TTL_MIN` | Thời gian giữ review và ảnh tạm (xóa lười khi có request, kể cả thư mục không còn session) |

- **Session là bắt buộc.** Trạng thái review nằm trong session Django (JSON: `fields`, `ocr_lines`, tên file ảnh tạm, giá trị sửa, ba cờ xác nhận, decision), tối đa 5 review mỗi session. Mỗi review chỉ session đã tạo ra nó mới xem được (trang review, kết quả, bổ sung ảnh, ảnh xem trước). Không lưu DB.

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
- `RECALLLENS_ENGINE=real` mà chưa có `src/modeling/app_api.py` (T2.05) hoặc thiếu gói OCR/artifacts: mọi bước cần engine báo trang lỗi `ARTIFACTS_MISSING` (503), không bao giờ thành `NOT_MATCHED`. Với `RECALLLENS_DATASET=csv` mà chưa có `csv_dataset`: `DATASET_LOAD_FAILED`.
- Thử trên điện thoại qua LAN (Cổng 1): đặt trong `.env` `DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,<IP LAN của máy>` (xem bằng `ipconfig`), chạy `python app/manage.py runserver 0.0.0.0:8000`, cho phép cổng 8000 qua tường lửa Windows (mạng Private), rồi mở `http://<IP LAN>:8000/` trên điện thoại cùng Wi-Fi hoặc hotspot. Không mở ra Internet. Camera trên trình duyệt di động cần HTTPS; qua HTTP thường vẫn dùng được "Chụp ảnh" (mở ứng dụng camera của máy) và "Chọn từ thư viện".
- Kịch bản demo: `docs/DEMO_SCRIPT.md`.

## Thiết kế

- **`engine_client.py`** là nơi duy nhất import `src.modeling` (AGENTS.md mục 6). Module engine được import lười: thiếu `src.modeling.app_api` (T2.05 chưa xong) thì trang báo `ARTIFACTS_MISSING`, app không tự viết wrapper thay. Hàm: `extract_images`, `decide`, `load_dataset`, `dataset_version`. `services.py` và `views.py` không import `src`; `tests/scanner/test_scanner_architecture.py` kiểm tra điều này.
- **Luồng:** upload → `extract_images` → trang review (`/scan/review/<id>/`) → người dùng sửa và tự tick xác nhận → `decide(fields, corrections, confirmations, dataset, input_source="OCR")` → kết quả (`/scan/result/<id>/`). Tra cứu thủ công dùng `input_source="MANUAL"` với 6 trường rỗng và `corrections` do người dùng nhập.
- **Cờ xác nhận:** ba ô (tên, số lô, phạm vi) luôn hiện bỏ chọn, kể cả khi quay lại sửa; code không bao giờ tự tick. `corrections` chỉ gồm trường người dùng sửa và không bật cờ nào; cờ chỉ lấy từ ô đã tick. Điền nhanh (chạm khung OCR, chọn mã lô gần giống) chỉ điền giá trị, bỏ tick ô xác nhận nếu đang tick, rồi cuộn tới ô đó; không tự gửi form.
- **Không OCR lại khi sửa/xác nhận:** mỗi lần gửi review chỉ gọi `decide`.
- **Chụp thêm ảnh:** hợp đồng chỉ có `extract_images(images)`, nên khi thêm ảnh thì OCR lại toàn bộ ảnh của review (đọc lại từ ảnh tạm) để trích xuất trên mọi dòng. Giữ giá trị người dùng đã sửa; bỏ decision và ba cờ xác nhận cũ vì văn bản OCR đã đổi.
- **Ảnh tạm:** ảnh gốc (để OCR lại) và bản xem trước JPEG (≤ 1280 px, đã xoay EXIF) nằm trong `RECALLLENS_TMP_DIR/<review_id>/`; polygon OCR nằm trong hệ tọa độ ảnh đã xoay nên SVG overlay dùng `viewBox` bằng kích thước đó. Xóa khi hết TTL, khi tạo review mới (dọn thư mục quá hạn), khi vượt 5 review/session, và khi OCR lỗi. Không log ảnh.
- **Lỗi kỹ thuật:** `EngineError` (6 mã hợp đồng mục 6) hiện thẻ ERROR màu xám với HTTP 400/500/503. Lỗi kỹ thuật không bao giờ trả về dưới dạng NOT_MATCHED.
- **Mã lô gần giống:** khi UNCERTAIN có hồ sơ ứng viên, trang review hỏi "Mã lô trên hộp là X hay Y?". Ký tự khác nhau được tô nổi bằng `char_diff` trong `messages.py`.
- **Ngôn từ:** nhãn trạng thái, lý do, trạng thái trường, gợi ý theo trường và thông báo lỗi nằm trong `messages.py` (nơi duy nhất ánh xạ sang tiếng Việt). NOT_MATCHED không dùng từ "an toàn". Thông điệp bắt buộc luôn hiện trong thẻ kết quả và ở footer, kèm ngày hoặc phiên bản dữ liệu thật (`dataset_version`).
- **Danh mục và trang chủ:** đọc DB qua read service của TV3 (`recalls.repository`: `list_records`, `get_record`, `get_dataset_state`), độc lập với `RECALLLENS_ENGINE` và `RECALLLENS_DATASET`; cần đã chạy `python app/manage.py import_recalls`, DB rỗng thì báo `DATASET_EMPTY`, lỗi đọc thì `DATASET_LOAD_FAILED`. `list_records` chỉ lọc một giá trị và so `icontains` (SQLite không gập hoa/thường có dấu), nên app nạp các dòng rút gọn theo `version_tag` rồi tìm/lọc nhiều giá trị trong bộ nhớ (không phân biệt hoa thường, giữ số 0 đầu). Trang chi tiết dùng `get_record`; chuỗi toàn số không được coi là khóa chính. Hồ sơ nhóm `review` được ghi rõ "Cần rà soát, không dùng làm căn cứ xác nhận".
- **Upload:** server kiểm tra số ảnh và dung lượng theo settings; định dạng (JPEG/MPO/PNG/WEBP) xác định bằng cách đọc nội dung qua Pillow, không dựa vào đuôi file. Proxy phía trước (nếu có) cần cho phép request đủ lớn (4 ảnh × 10 MB). HEIC chưa hỗ trợ.

## Còn chờ

- **T2.05 (Kim):** `src.modeling.app_api` (engine thật) và `src.modeling.csv_dataset`. Đến lúc đó, `RECALLLENS_ENGINE=real` báo `ARTIFACTS_MISSING`; kịch bản `docs/DEMO_SCRIPT.md` (mã lô thật) chỉ chạy được với engine thật.
- **Điện thoại thật:** chưa chạy trên điện thoại thật qua LAN; mới kiểm tra bằng Edge ở khổ 360 px với engine mock.
