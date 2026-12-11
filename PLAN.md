# PLAN.md — RecallLens: 08/12 → 10/12/2026

Giờ Việt Nam (UTC+7). Bản 1, tạo 08/12/2026 23:00 từ tài liệu "RecallLens – Đề tài hoàn chỉnh & kế hoạch phân công". Thứ tự đọc: `AGENTS.md` (quy tắc) → file này (việc) → `docs/SPEC_SEED.md` (bối cảnh) → `docs/APP_INTEGRATION.md` (hợp đồng).

Việc ngoài code (đăng ký, email BTC, sync 15 phút lúc 09:00 và 21:00 mỗi ngày) do người làm, không giao cho Claude Code.

Phạm vi file này: chỉ các task 08/12–10/12. Mã task trùng với tài liệu kế hoạch; việc ngày 11/12 (T1.08–T1.11, T2.09–T2.12, T3.08–T3.11, T4.06–T4.07) và các mốc G.xx chưa có ở đây, sẽ bổ sung vào cuối ngày 10/12 sau Cổng 2. Mốc cứng: feature freeze 11/12 12:00, tag `demo-ssiic-v0.1` 11/12 18:00, khóa code 11/12 21:30, vòng loại 12/12 07:30.

## Cách dùng với Claude Code

- Chạy `claude` tại gốc repo. Nói vai ("Tôi là TV3") hoặc tạo file `.role` chứa `TV3`.
- Làm một việc: `/task T3.02`. Trước khi mở PR: `/dod`.
- Trạng thái: `[ ]` chưa làm, `[~]` đang làm, `[x]` xong. Chỉ tick `[x]` khi lệnh "Nghiệm thu" pass; ghi bằng chứng vào bảng Nhật ký cuối file.
- Bị chặn bởi đầu vào của người khác: làm phần không phụ thuộc, dùng mock (`RECALLLENS_ENGINE=mock`) hoặc fixture, ghi blocker vào Nhật ký. Không đoán.

## Cổng kiểm soát

| Cổng | Hạn | Điều kiện qua cổng | Nếu trượt |
| --- | --- | --- | --- |
| Cổng 0 | 08/12 23:59 | Smoke test môi trường xong (T2.01); chữ ký ba hàm chốt (T2.02 + T3.01) | Chốt lại sáng 09/12 trước 09:00; không dựng module khi chưa chốt hợp đồng |
| Cổng 1 | 09/12 21:00 | Lát cắt dọc chạy trên điện thoại thật qua LAN, engine thật + dữ liệu từ CSV: chọn ảnh → trích xuất → xác nhận → đối sánh → kết quả ba trạng thái | Sáng 10/12 dừng phần nâng cao của danh mục (T4.05); TV4 và TV2 sửa luồng trước |
| Cổng 2 | 10/12 18:00 | `main` chạy trọn luồng với DB thật; admin đăng nhập và import chạy; Research hiển thị; mọi PR đã có reviewer | Đóng băng P0 ở scanner, tra cứu thủ công, import, admin; bỏ phần tương tác của trang đánh giá |

## Bảng tổng

| Mã | Hạn | Chủ | Việc |
| --- | --- | --- | --- |
| T2.01 | 08/12 23:30 | Kim | Smoke test môi trường, chốt phiên bản Python |
| T2.02 + T3.01 | 08/12 23:59 | Kim, Tây | Chốt chữ ký ba hàm, đối chiếu code thật |
| T3.02 | 09/12 08:30 | Tây | Django skeleton |
| T2.03 | 09/12 10:00 | Kim | Fixture ba trạng thái, mock engine, hợp đồng v0.1 |
| T1.01 | 09/12 10:00 | Hội | SRS rút gọn, Use Case, ma trận thể lệ |
| T4.01 | 09/12 11:00 | Tiên | base.html, CSS responsive, route scanner |
| T1.02 | 09/12 12:00 | Hội | Khung app research |
| T2.04 | 09/12 12:00 | Kim | Danh mục artifacts cho Hội |
| T3.03 | 09/12 12:00 | Tây | Schema dữ liệu, models, import dry-run |
| T1.03 | 09/12 15:00 | Hội | Bộ CSV kiểm thử import |
| T2.05 | 09/12 15:00 | Kim | Wrapper `extract_images`, `decide`, adapter CSV |
| T1.04 | 09/12 18:00 | Hội | Research: Data Overview, Data Quality |
| T3.04 | 09/12 18:00 | Tây | Import thật, `load_recall_dataset()` v1 |
| T4.02 | 09/12 18:00 | Tiên | Upload, camera, preview, form xác nhận |
| T4.03 | 09/12 21:00 | Tiên | Cổng 1: view scanner gọi engine thật |
| T2.06 | 09/12 21:00 | Kim | Cổng 1: sửa lỗi phía engine |
| T3.05 | 10/12 10:00 | Tây | Django Admin, phân quyền |
| T1.05 | 10/12 12:00 | Hội | 20–30 ảnh thật và nhãn tay |
| T2.07 | 10/12 12:00 | Kim | Nối `decide()` với DB thật |
| T3.06 | 10/12 12:00 | Tây | Read service, adapter DB kèm version, cache |
| T4.04 | 10/12 12:00 | Tiên | Trang kết quả hoàn chỉnh |
| T1.06 | 10/12 16:00 | Hội | Research: EDA, đánh giá M0–M2 |
| T4.05 | 10/12 16:00 | Tiên | Trang chủ, tra cứu thủ công, danh mục |
| T3.07 | 10/12 18:00 | Tây | Cổng 2: review và merge |
| T2.08 | 10/12 20:00 | Kim | Chạy mini-test lần 1 |
| T1.07 | 10/12 21:00 | Hội | SYSTEM_DESIGN.md và khung báo cáo |

---

## Đêm nay, 08/12 (Thứ Ba)

### [x] T2.01 · Smoke test môi trường — Kim · Hạn 08/12 23:30
- Phụ thuộc: không. Đọc trước: `scripts/smoke_env.py`.
- Việc:
  1. Chạy `python scripts/smoke_env.py`, rồi `python scripts/smoke_env.py --image <ảnh bao bì>`.
  2. Ghi `docs/ENV.md`: phiên bản Python, hệ điều hành, phiên bản các gói chính, thời gian khởi tạo OCR và thời gian một ảnh (lần đầu và các lần sau), lệnh tạo venv.
  3. Chốt Python: dùng 3.14 nếu mọi import pass và OCR chạy; nếu không, lùi về phiên bản gần nhất mà `django`, `onnxruntime`, `rapidocr`, `pillow`, `numpy` đều có bản cài, rồi chạy lại script.
  4. Báo kết quả vào nhóm.
- Nghiệm thu: `python scripts/smoke_env.py` in `SMOKE: PASS` và thoát mã 0; `docs/ENV.md` có phiên bản và lệnh.

### [x] T2.02 + T3.01 · Chốt hợp đồng ba hàm — Kim, Tây · Hạn 08/12 23:59 (ghi vào tài liệu trước 09/12 09:00)
- Trạng thái 09/12: xong. Kim và Tây đã xác nhận hợp đồng v0.2 (ô xác nhận ở đầu `docs/APP_INTEGRATION.md`). Lệch nghiệm thu: các commit T2.02 không chỉ gồm `docs/APP_INTEGRATION.md` (kèm `PLAN.md`, `docs/KNOWN_ISSUES.md`, sửa `tests/webapp/conftest.py` theo văn bản nhóm).
- Phụ thuộc: không. Đọc trước: `docs/APP_INTEGRATION.md`, `src/modeling/pipeline.py`, `matching.py`, `extraction.py`.
- Việc:
  1. Kim: đối chiếu bản nháp hợp đồng với code thật; điền bảng "Xác minh với code thật" (chữ ký `analyze_images`, hàm tạo và `match` của `RecallMatcher`, kiểu của `images`, danh sách mã state và mã reason có thật); sửa chỗ nháp lệch với code; nâng tài liệu lên v0.1.
  2. Tây: xác nhận định dạng `load_recall_dataset()` (danh sách dict đúng tên cột CSV đã xử lý, thêm `version`). Chưa biết tên cột: ghi "chờ T3.03".
  3. Hai người xác nhận bằng văn bản trong nhóm.
  4. (09/12) Nâng lên v0.2 theo văn bản nhóm "Xác nhận hợp đồng tích hợp DSC – SSIIC": R1–R6, cờ chỉ từ `confirmations`, chốt chặn review, `DATASET_INVALID`/`DATASET_LOAD_FAILED`, `*, input_source`, kế hoạch kiểm thử. Kim và Tây tự tích ô xác nhận ở đầu tài liệu.
- Không sửa `src/` ở bước này.
- Nghiệm thu: bảng xác minh không còn ô `?`; commit chỉ gồm `docs/APP_INTEGRATION.md`; hai ô xác nhận v0.2 đã tích (do chính Kim và Tây).

---

## 09/12 (Thứ Tư)

### [x] T3.02 · Django skeleton — Tây · Hạn 09/12 08:30
- Phụ thuộc: T2.01. Đọc trước: AGENTS.md mục 4–6, `docs/ENV.md`.
- Việc:
  1. Cài gói đã chốt (`django`, `python-dotenv`, `pillow`, `pytest`, `pytest-django`, gói engine theo `docs/ENV.md`) và pin vào `requirements.txt` bằng đúng phiên bản đã chạy được.
  2. `django-admin startproject config app`, rồi trong `app/` chạy `python manage.py startapp accounts`, `recalls`, `scanner`, `research`.
  3. `config/settings.py`: đọc biến môi trường (`.env`); `REPO_ROOT = BASE_DIR.parent` và `sys.path.insert(0, str(REPO_ROOT))` để `import src...` chạy được; `LANGUAGE_CODE='vi'`, `TIME_ZONE='Asia/Ho_Chi_Minh'`; `TEMPLATES[0]['DIRS']=[BASE_DIR/'templates']`; `STATICFILES_DIRS=[BASE_DIR/'static']`; SQLite tại `REPO_ROOT/db.sqlite3`; `DEBUG` và `ALLOWED_HOSTS` từ env; các biến `RECALLLENS_*` (xem `.env.example`) thành hằng số trong settings.
  4. Mỗi app có `urls.py` với `app_name`. `config/urls.py` include: `/`, `/scan/`, `/lookup/`, `/catalog/` → scanner; `/research/` → research; `/recalls/` → recalls (rỗng); `/accounts/` → accounts (rỗng); `/admin/`.
  5. View tạm: trang chủ scanner và `/research/` trả HTML tối thiểu, status 200 (TV4 và TV1 sẽ thay).
  6. `pytest.ini`: `DJANGO_SETTINGS_MODULE = config.settings`, `pythonpath = . app`, `testpaths = tests`. Thêm `tests/test_smoke.py`: GET `/` và `/research/` trả 200.
  7. `README.md` ngắn: cách chạy từ clone sạch. Cập nhật `.env.example` nếu thêm biến.
  8. Đẩy thẳng lên `main` (ngoại lệ duy nhất, vì chưa có gì để review) và tag `skeleton-v0`.
- Nghiệm thu: clone sạch → tạo venv → `pip install -r requirements.txt` → `python app/manage.py migrate` → `python app/manage.py runserver`; mở `/`, `/research/`, `/admin/login/` không lỗi 500. `python -m pytest -q` pass. Tag `skeleton-v0` có trên `main`.

### [x] T2.03 · Fixture ba trạng thái, mock engine, hợp đồng v0.1 — Kim · Hạn 09/12 10:00
- Trạng thái 09/12: xong, commit `41e8fdf`. Hợp đồng đã lên v0.3 (mục 6, 7). Mock chạy `RecallMatcher` thật trên `dataset_min`, nên `0725` chỉ ra `MATCHED` khi đủ cờ xác nhận (quy tắc 5); `O725` chưa xác nhận ra `UNCERTAIN`, đã xác nhận ra `NOT_MATCHED`.
- Phụ thuộc: T2.02. Đọc trước: `docs/APP_INTEGRATION.md` (mục Fixtures).
- Việc:
  1. Tạo `tests/fixtures/engine/`: `ocr_fields_matched.json`, `decision_matched.json`, `decision_not_matched.json`, `decision_uncertain_0725_o725.json`, `decision_uncertain_missing_batch.json`, `decision_uncertain_review_record.json`, `decision_uncertain_conditional.json`, `engine_error_ocr_failed.json`, `dataset_min.json` (nhóm clean, review, supplement nhỏ, gồm lô "0725" và "0001", `version` = `fixture-1`).
  2. Dữ liệu fixture phải rõ ràng là giả (tên "SẢN PHẨM MẪU A", số văn bản "VB-MẪU-001"); mọi decision mock có `"mock": true`.
  3. Tạo `src/modeling/app_api_mock.py` với cùng chữ ký `extract_images`, `decide` như hợp đồng v0.2, kể cả `decide(..., *, input_source="OCR")` nhận `OCR`/`MANUAL`. `dataset_min.json` đúng hợp đồng mục 5 (đủ 62 khóa, mọi giá trị `str`). Quy tắc tất định theo `batch_number`: `0725` → MATCHED, `O725` → UNCERTAIN, `9999` → NOT_MATCHED, rỗng → UNCERTAIN thiếu mã, `ERR` → raise `EngineError`.
  4. Cập nhật `docs/APP_INTEGRATION.md` (liệt kê fixture thật đã có). Báo nhóm để TV4 và TV1 chạy mock.
- Nghiệm thu: `python -m pytest tests/modeling/test_fixtures.py -q` pass (test kiểm mỗi fixture đúng schema trong hợp đồng: `status` thuộc ba trạng thái, `batch_number` là `str`, `evidence` đủ khóa).

### [x] T1.01 · SRS rút gọn, Use Case, ma trận thể lệ — Hội · Hạn 09/12 10:00
- Phụ thuộc: không. Đọc trước: `docs/SPEC_SEED.md`.
- Việc: viết `docs/REQUIREMENTS.md` (v1): mục đích; phạm vi P0 và phần hoãn (theo `SPEC_SEED.md` mục 3); tác nhân; Use Case (nhận diện từ ảnh, tra cứu thủ công, xem danh mục, đăng nhập admin, import hồ sơ, duyệt hồ sơ, xem Research); FR và NFR; ma trận FR ↔ Điều thể lệ ↔ 5 nhóm tiêu chí Điều 8; giả định và giới hạn.
- Nghiệm thu: lệnh sau thoát mã 0 và in `[]`:
  `python -c "import sys;t=open('docs/REQUIREMENTS.md',encoding='utf-8').read();m=[f'FR{n:02d}' for n in list(range(1,12))+[14,15,16,20,21,22] if f'FR{n:02d}' not in t];print(m);sys.exit(1 if m else 0)"`

### [x] T4.01 · Layout chung, CSS responsive, route scanner — Tiên · Hạn 09/12 11:00
- Phụ thuộc: T3.02. Đọc trước: AGENTS.md mục 6.
- Việc:
  1. `app/templates/base.html`: viewport meta, khối `title`, `content`, `extra_head`, `extra_js`; thanh điều hướng (Trang chủ, Quét ảnh, Tra cứu, Danh mục, Nghiên cứu); chân trang có thông điệp phạm vi dữ liệu.
  2. Bootstrap tải về đặt ở `app/static/common/vendor/` (demo offline, không CDN). `static/common/css/tokens.css`: biến màu và cỡ chữ; ba trạng thái phân biệt bằng nhãn chữ và biểu tượng, không chỉ bằng màu.
  3. `app/scanner/urls.py`: `/` (home), `/scan/` (upload), `/scan/review/<review_id>/`, `/scan/result/<review_id>/`, `/lookup/`, `/catalog/`, `/catalog/<id>/`. Mỗi route có view tạm kế thừa `base.html`.
  4. Banner "DỮ LIỆU MÔ PHỎNG" hiển thị khi `RECALLLENS_ENGINE=mock`.
  5. Báo TV1 và TV3 để template của họ kế thừa `base.html`.
- Nghiệm thu: `python -m pytest tests/scanner -q` (mỗi route trả 200 và dùng `base.html`); kiểm tay: DevTools 360px không có thanh cuộn ngang.

### [x] T1.02 · Khung app research — Hội · Hạn 09/12 12:00
- Phụ thuộc: T3.02, T4.01. Đọc trước: AGENTS.md mục 2 (quy tắc 7, 8).
- Việc:
  1. `app/research/`: `urls.py` (`/research/`, `/research/data-quality/`, `/research/eda/`, `/research/evaluation/`), `views.py`, `artifacts.py`, template `research/*.html` kế thừa `base.html`.
  2. `artifacts.py`: `load_json(rel)`, `load_csv(rel)` (đọc `dtype=str`), `list_files(subdir)`; trả về `ArtifactResult(status, data, path, message)` với `status` là `ok`, `missing` hoặc `invalid`; không ném lỗi ra view.
  3. Hình ảnh trong `artifacts/figures/` phục vụ qua một view `/research/figure/<name>` chỉ cho tên nằm trong danh sách tệp thật (chặn path traversal).
  4. Chọn một thư viện biểu đồ (mặc định Chart.js), đặt cục bộ ở `app/research/static/research/vendor/`. Không CDN.
  5. Thiếu artifacts: mọi trang vẫn trả 200 và hiện "chưa có dữ liệu" kèm đường dẫn tệp thiếu.
- Nghiệm thu: `python -m pytest tests/research -q` (các trang trả 200 khi thư mục artifacts rỗng; `/research/figure/..%2f..%2fsettings.py` trả 404).

### [x] T2.04 · Danh mục artifacts cho Hội — Kim · Hạn 09/12 12:00
- Trạng thái 10/12: xong, `artifacts/README.md` liệt kê 119 tệp (đệ quy). Ghi chú: lệnh nghiệm thu chỉ quét cấp 1 (`glob('*')`), nơi chỉ có `.gitkeep`; đã kiểm thêm bằng `rglob` cả `data/benchmark`.
- Phụ thuộc: không.
- Việc: viết `artifacts/README.md`: bảng mọi tệp trong `artifacts/figures`, `artifacts/metrics`, `data/benchmark` (đường dẫn, nội dung, cách tạo, khóa chính của schema, snapshot). Chỉ đọc và mô tả, không sửa nội dung tệp.
- Nghiệm thu: lệnh sau in `[]`:
  `python -c "import pathlib as p;t=open('artifacts/README.md',encoding='utf-8').read();print([f.name for d in ('artifacts/figures','artifacts/metrics') for f in p.Path(d).glob('*') if f.is_file() and f.name not in t])"`

### [x] T3.03 · Schema dữ liệu, models, import dry-run — Tây · Hạn 09/12 12:00
- Phụ thuộc: T3.02. Đọc trước: `data/processed/*.csv` (header và vài dòng), `docs/APP_INTEGRATION.md` v0.2 (mục 5, 5.1, 8.3).
- Việc:
  1. Đọc header ba tệp `recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv` (đọc `dtype=str`). Ghi `docs/DATA_SCHEMA.md`: tên cột, ý nghĩa, ví dụ không chứa dữ liệu cá nhân, cột nào là định danh nguồn ổn định. Không xác định được định danh ổn định thì DỪNG và hỏi; không tự tạo khóa từ tên + mã lô.
  2. `app/recalls/models.py` (đề xuất): `Product`, `RecallNotice`, `RecallRecord` (có `source_group` ∈ clean|review|supplement, `review_status`, `is_active`, `batch_number`, `batch_key` là `CharField`, ngày raw và chuẩn hóa, `recall_scope`, `geographic_scope`, `status_as_of_snapshot`, `version`), `ImportRun`, `DatasetState` (một dòng: `snapshot_label`, `version`, `updated_at`). Mọi cột `RecallMatcher` cần phải có (đối chiếu `DATA_SCHEMA.md`). `record_id` nguồn là unique và là khóa upsert; ID Django chỉ dùng nội bộ (R4). Hợp đồng v0.2:
     - R1: lưu nguyên các cột dẫn xuất `*_key`, `*_norm` từ CSV; khi thêm hoặc sửa thì tính lại bằng logic có sẵn trong repo (`src/utils/data_utils.py`, `src/preprocessing/recall_preprocessing.py`), không tự viết normalization.
     - R2: mã lô là `CharField`, không `IntegerField`.
     - R3: mọi trường văn bản mặc định `""`, không `null`, để `load_recall_dataset()` trả đủ 62 khóa kiểu `str`.
     - R6: `DatasetState.version` là số nguyên tăng dần.
  3. Migration. Lệnh `import_recalls` (`app/recalls/management/commands/import_recalls.py`) với `--dry-run`, `--data-dir`, `--backup`. Dry-run in, theo từng tệp: số dòng đọc, hợp lệ, trùng, lỗi nguồn, lỗi mã hoặc ngày; không ghi DB. Validation theo nhóm và `recall_scope` (hợp đồng mục 5.1): "thiếu mã lô" chỉ là lỗi với dòng `SPECIFIC_BATCH` thuộc clean; không bỏ dòng review, hay dòng `ALL_BATCHES`/`CONDITIONAL`, vì thiếu mã lô.
- Nghiệm thu: `python app/manage.py makemigrations --check` không báo thay đổi; `python app/manage.py migrate`; `python app/manage.py import_recalls --dry-run` in số dòng đọc khớp số dòng thật của CSV, và cả 48 dòng supplement (mã lô rỗng) được tính là hợp lệ; `python -m pytest tests/recalls -q`.

### [x] T1.03 · Bộ CSV kiểm thử import — Hội · Hạn 09/12 15:00
- Phụ thuộc: T3.03 (cần `docs/DATA_SCHEMA.md`). Đọc trước: `docs/DATA_SCHEMA.md`.
- Việc: tạo `data/test_fixtures/import/<kịch bản>/` với ba tệp đúng tên chuẩn (`recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv`; tệp không dùng chỉ có header). Header copy y hệt tệp thật. Kịch bản: `leading_zero` (lô "0001", "0725"), `duplicates` (trùng định danh nguồn), `bad_rows` (ngày sai, thiếu mã lô, thiếu nguồn; theo hợp đồng v0.2 mục 5.1, thiếu mã lô chỉ là lỗi ở dòng clean `SPECIFIC_BATCH`, dòng supplement `ALL_BATCHES` thiếu mã lô vẫn hợp lệ), `same_name_diff_lot`, `o_vs_0` ("O725" cạnh "0725"). Dữ liệu rõ ràng là giả. Thêm `data/test_fixtures/import/expected.json` (theo kịch bản và theo tệp: số dòng đọc, hợp lệ, trùng, lỗi) và `README.md` mô tả.
- Ghi chú từ TV3 (Tây): Importer có thêm 2 mã lỗi `derived_error` và `scope_error` (xem `docs/DATA_SCHEMA.md` mục 4.2). Khi sửa cột gốc trong fixture, cần tính lại đúng 8 cột dẫn xuất bị kiểm tra (`product_key`, `batch_key`, `batch_candidate_key`, `manufacturer_key`, `package_key`, `manufacture_date_norm`, `expiry_date_norm`, `notice_date_norm`) để tránh bị loại nhầm bởi `derived_error`; gợi ý tái sử dụng hàm `with_derived()` trong `tests/recalls/recall_fixtures.py`.
- Nghiệm thu: mỗi CSV có header trùng tệp thật; mọi kịch bản có mục trong `expected.json`; sau T3.03, `python app/manage.py import_recalls --dry-run --data-dir data/test_fixtures/import/<kịch bản>` khớp `expected.json`.

### [x] T2.05 · Wrapper engine và adapter CSV — Kim · Hạn 09/12 15:00
- Trạng thái 10/12: nghiệm thu pass trên nhánh `feature/tv2-engine`. Đã merge `origin/feature/tv4-scanner` (KI-05 Tiên sửa ở `7483745`) vào nhánh: toàn repo 352 passed; sẵn sàng mở PR vào `main`. Lệch hợp đồng nhỏ: 10 MB kiểm bằng giới hạn điểm ảnh (KI-06).
- Phụ thuộc: T2.02, T2.03. Đọc trước: `docs/APP_INTEGRATION.md`, `src/modeling/pipeline.py`, `matching.py`, `extraction.py`.
- Việc:
  1. `src/modeling/app_api.py`: `EngineError(code, message)` với code `INVALID_IMAGE`, `OCR_FAILED`, `ARTIFACTS_MISSING`, `DATASET_EMPTY`, `DATASET_INVALID`, `DATASET_LOAD_FAILED`; `extract_images(images, variant="original")` → `{ocr_lines, fields}`; `decide(fields, corrections, confirmations, dataset, *, input_source="OCR")` → decision. Ba cờ xác nhận chỉ lấy từ `confirmations`; chốt chặn review (hợp đồng v0.2 mục 4.5, KI-01); kiểm dataset một lần mỗi `version` (`DATASET_INVALID`). Giữ `analyze_images` cũ nguyên hành vi.
  2. Engine OCR tạo lười một lần (singleton). `RecallMatcher` cache theo `dataset["version"]`.
  3. Giới hạn tối đa 4 ảnh, mỗi ảnh tối đa 10 MB (kiểm cả ở đây, không chỉ ở UI). Bảo toàn số 0 đầu mã lô. Lỗi kỹ thuật ném `EngineError`, không trả decision.
  4. `src/modeling/csv_dataset.py`: `load_recall_dataset_from_csv(data_dir)` → `{clean, review, supplement, version}` đọc `dtype=str`; `version` dạng `csv-<snapshot>`; không tự đặt snapshot mới.
  5. Unit test trong `tests/modeling/` dùng fixture T2.03, tách hai file theo hợp đồng v0.2 mục 8: contract test dataset (8.1, chạy trên adapter CSV) và hành vi wrapper (8.2: cờ chỉ từ `confirmations`, review `ALL_BATCHES` → `UNCERTAIN SOURCE_REVIEW_REQUIRED`, `MANUAL`, mọi mã `EngineError`); test hồi quy: `analyze_images` cũ cho cùng kết quả trên 2–3 ca.
- Nghiệm thu: `python -m pytest tests/modeling -q` pass.

### [~] T1.04 · Research: Data Overview, Data Quality — Hội · Hạn 09/12 18:00
- Phụ thuộc: T1.02, T2.04. Đọc trước: `artifacts/README.md`.
- Việc: trang `/research/` và `/research/data-quality/`: ngày snapshot 06/12/2026; số dòng đếm trực tiếp từ `data/processed/*.csv` lúc chạy (kỳ vọng 227 clean, 11 review, 48 supplement gồm 47 toàn sản phẩm và 1 có điều kiện); mô tả tiền xử lý. Nguồn mô tả tiền xử lý là báo cáo DSC hoặc notebook; không có nguồn thì ghi "chưa có mô tả", không bịa. Mỗi hình có tiêu đề, đơn vị, nguồn.
- Nghiệm thu: `python -m pytest tests/research -q`; test so số đếm với 227, 11, 48 trên snapshot thật.

### [x] T3.04 · Import thật và `load_recall_dataset()` v1 — Tây · Hạn 09/12 18:00
- Phụ thuộc: T3.03, T1.03. Đọc trước: `docs/DATA_SCHEMA.md`.
- Việc:
  1. `import_recalls` (không `--dry-run`): `transaction.atomic`; upsert theo `record_id` nguồn; tạo hoặc cập nhật `Product`, `RecallNotice`, `RecallRecord`; ghi `ImportRun`. `DatasetState.version` tăng đúng 1 lần, trong cùng transaction, và chỉ khi dữ liệu đối sánh thực sự thay đổi (R6). `--backup` sao chép `db.sqlite3` vào `backups/` trước khi ghi.
  2. Rollback toàn bộ khi lỗi nghiêm trọng (thiếu cột bắt buộc, lỗi IO, vi phạm ràng buộc DB); khi rollback, version không tăng. Dòng lỗi mềm được bỏ qua và ghi vào `ImportRun.errors`: ngày sai; thiếu nguồn; thiếu mã lô ở dòng `SPECIFIC_BATCH` thuộc clean. Không bỏ dòng review hay dòng `ALL_BATCHES`/`CONDITIONAL` vì thiếu mã lô (hợp đồng mục 5.1).
  3. Nhóm review nhập với `review_status='needs_review'`; không có đường nào đưa dòng review vào nhóm clean khi import.
  4. `app/recalls/repository.py`: `load_recall_dataset()` → `{clean, review, supplement, version}` đúng hợp đồng v0.2 mục 5. Mỗi dict có đủ 62 khóa đúng tên cột CSV, mọi giá trị `str`, ô thiếu là `""`; ID Django không xuất hiện. `clean` và `supplement` chỉ lấy `is_active=True`; `review` lấy cả nhóm review (trừ `rejected`) vì nhóm này chỉ để yêu cầu xác minh.
- Nghiệm thu: import hai lần không nhân đôi bản ghi và không tăng version lần hai; số bản ghi theo nhóm khớp CSV (kỳ vọng 227, 11, 48); lô "0001" giữ nguyên; cột `*_key`, `*_norm` bằng đúng CSV theo `record_id`; file lỗi nghiêm trọng không ghi gì và không tăng version; `python -m pytest tests/recalls -q` (có TC07 và các ca hợp đồng mục 8.3).

### [x] T4.02 · Upload, camera, preview, form xác nhận — Tiên · Hạn 09/12 18:00
- Phụ thuộc: T4.01, T2.03 (mock). Đọc trước: `docs/APP_INTEGRATION.md`.
- Việc:
  1. `scanner/upload.html`: hai nút, "Chụp ảnh" (`<input type="file" accept="image/*" capture="environment">`) và "Chọn từ thư viện" (cho chọn nhiều); xem trước ảnh, xóa, chụp lại, tối đa 4 ảnh; kiểm tra phía client (loại, ≤ 10 MB); trạng thái loading khi gửi; thông báo lỗi rõ.
  2. Phía server (Django Form): kiểm loại và nội dung ảnh bằng Pillow, kích thước, số lượng. Ảnh tạm lưu ở `tmp/uploads/<review_id>/`, xóa sau khi có kết quả hoặc sau TTL (`RECALLLENS_UPLOAD_TTL_MIN`). Không log ảnh.
  3. `scanner/review.html`: hiển thị từng trường (giá trị, trạng thái, ứng viên), cho sửa; ba ô xác nhận (tên, mã lô, phạm vi) mặc định bỏ chọn; nút "Bổ sung ảnh".
  4. Trạng thái review lưu trong session Django (fields, ocr_lines tối thiểu, đường dẫn ảnh tạm), không lưu DB, không lưu ảnh lâu.
  5. Chạy với `RECALLLENS_ENGINE=mock` cho đến khi T2.05 xong.
- Nghiệm thu: `python -m pytest tests/scanner -q` (ảnh sai loại, quá lớn, quá 4 ảnh bị từ chối; ba ô xác nhận mặc định bỏ chọn); chạy thử trên điện thoại thật với mock.

### [x] T4.03 · Cổng 1: view scanner gọi engine thật — Tiên · Hạn 09/12 21:00
- Phụ thuộc: T4.02, T2.05. Đọc trước: `docs/APP_INTEGRATION.md`.
- Việc:
  1. `app/scanner/engine_client.py`: nơi duy nhất import `src.modeling`. Chọn engine theo `RECALLLENS_ENGINE` (`real` → `app_api`, `mock` → `app_api_mock`) và dữ liệu theo `RECALLLENS_DATASET` (`csv` → `csv_dataset`, `db` → `recalls.repository`).
  2. View: gửi ảnh → `extract_images` → trang review; gửi review → ghép `corrections` và `confirmations` từ thao tác người dùng → `decide(..., input_source="OCR")` → trang kết quả. Bắt `EngineError` (mọi mã ở hợp đồng v0.2 mục 6) và hiển thị trang lỗi riêng; không bao giờ hiển thị lỗi kỹ thuật thành `NOT_MATCHED`. Với `RECALLLENS_DATASET=db`, `engine_client.py` bọc mọi exception của `recalls.repository.load_recall_dataset()` thành `EngineError("DATASET_LOAD_FAILED")`.
  3. Trang kết quả ở bước này hiển thị thô: status, reason, danh sách evidence.
  4. Thử trên điện thoại thật: `python app/manage.py runserver 0.0.0.0:8000`, thêm IP LAN vào `DJANGO_ALLOWED_HOSTS`, kiểm tra tường lửa.
- Nghiệm thu (Cổng 1): điện thoại thật qua LAN chụp một ảnh → thấy trường OCR → xác nhận → nhận một trong ba trạng thái; lưu ảnh chụp màn hình vào `docs/evidence/gate1/`; `python -m pytest tests/scanner -q` pass.

### [x] T2.06 · Cổng 1: sửa lỗi phía engine — Kim · Hạn 09/12 21:00
- Phụ thuộc: T2.05. Việc: ngồi cùng Tiên chạy Cổng 1; sửa mọi lỗi phát sinh ở `src/` (kiểu dữ liệu ảnh, mã state, mã reason, thời gian khởi tạo OCR). Không sửa code của Tiên; cần đổi hợp đồng thì cập nhật `docs/APP_INTEGRATION.md` và báo nhóm.
- Nghiệm thu: Cổng 1 qua; `python -m pytest tests/modeling -q` pass.
- Trạng thái 10/12: `[~]`. Phần engine xong và đã thử Cổng 1 mô phỏng trên máy dev (Django test client, engine thật + CSV): sửa KI-04 (nhãn mất dấu). **Chưa xong**: Cổng 1 trên điện thoại thật qua LAN cùng Tiên (blocker T4.02), ảnh chụp ở `docs/evidence/gate1/` (TV4).
- Trạng thái 10/12 22:30: `[x]`. Cổng 1 trên điện thoại thật đã qua trong T4.03 (`docs/evidence/gate1/`, chạy với engine trên `main` trước bản sửa này). Thêm KI-10 vào `extract_app` (nhãn đứng riêng dòng → `REVIEW_UNPARSED` + ứng viên dòng kế, không tự điền; lọc gợi ý tên). `extract` của DSC không đổi. Còn lại: chạy lại trên điện thoại với bản này, gộp vào bước điện thoại của Cổng 2 (T3.07).

---

## 10/12 (Thứ Năm)

### [x] T3.05 · Django Admin và phân quyền — Tây · Hạn 10/12 10:00
- Phụ thuộc: T3.04. Đọc trước: `docs/DATA_SCHEMA.md`.
- Việc:
  1. Đăng ký `Product`, `RecallNotice`, `RecallRecord`, `ImportRun` trong `app/recalls/admin.py`. `RecallRecord`: `list_display`, `list_filter` (`source_group`, `review_status`, `is_active`, `recall_scope`), `search_fields` (tên sản phẩm, mã lô, số văn bản). `ImportRun` chỉ đọc.
  2. Nhóm quyền `DataAdmin` (CRUD các model recalls). Action trong Admin: "Vô hiệu hóa" và "Kích hoạt" (đặt `is_active`); "Duyệt đưa vào clean" cho dòng review (đặt `source_group='clean'`, `review_status='approved'`) chỉ cho người có quyền, không kích hoạt dòng mơ hồ. Theo hợp đồng mục 5.1, không có đường tự động nào đưa review vào clean. Thao tác duyệt phải: (a) qua kiểm tra nghiệp vụ (danh sách cụ thể chốt và ghi ở `docs/DATA_SCHEMA.md`, tối thiểu có mã lô, tên, nguồn văn bản và `recall_scope` hợp lệ); (b) tính lại cột dẫn xuất bằng logic có sẵn (R1); (c) tăng version trong cùng transaction. Không đạt thì từ chối và báo lý do.
  3. Mỗi lần sửa hồ sơ làm thay đổi dữ liệu đối sánh thì tăng `DatasetState.version` trong cùng transaction (signal hoặc `save_model`); sửa thất bại thì không tăng. Nhật ký tối thiểu dùng `LogEntry` có sẵn của Django Admin.
  4. Không đặt mật khẩu mặc định trong repo. README ghi: tạo admin bằng `python app/manage.py createsuperuser`.
- Nghiệm thu: `python -m pytest tests/recalls tests/accounts -q` (TC08: khách vào `/admin/` bị chuyển tới đăng nhập, khách vẫn vào được `/` và `/lookup/`; sửa hồ sơ làm tăng `version`).

### [x] T3.06 · Read service và adapter DB kèm version — Tây · Hạn 10/12 12:00
- Phụ thuộc: T3.04, T3.05.
- Việc: trong `app/recalls/repository.py` thêm `list_records(filters, page)` (lọc theo tên, mã lô, nguồn), `get_record(id)`, `get_dataset_state()`; `load_recall_dataset()` trả `version` dạng `<snapshot_label>#<DatasetState.version>` (R6, `DatasetState.version` là số nguyên); cache kết quả theo `DatasetState.version` và vô hiệu khi version đổi. Dữ liệu trả ra vẫn đúng hợp đồng v0.2 mục 5 (62 khóa, `str`, `""`).
- Nghiệm thu: test cho thấy sửa một hồ sơ trong Admin thì lần gọi `load_recall_dataset()` kế tiếp trả `version` mới và dữ liệu mới; `python -m pytest tests/recalls -q` pass.

### [x] T2.07 · Nối `decide()` với DB thật — Kim · Hạn 10/12 12:00
- Phụ thuộc: T3.06. Đọc trước: `app/recalls/repository.py`.
- Việc: chạy engine với `RECALLLENS_DATASET=db`. Chạy contract test 8.1 trên adapter DB. Tương đương CSV–DB theo hợp đồng v0.2 mục 8.4 (file test riêng, tách khỏi test hành vi wrapper): cùng git SHA engine, 1.800 ca split `test` của `data/benchmark/matching_controlled.csv` cộng ca bổ sung review, supplement `ALL_BATCHES`/`CONDITIONAL` và thiếu cờ; so `status`, `reason`, `record_id` của `evidence` và `candidates`; kết quả ghi `artifacts/metrics/equivalence_csv_db_v1/`; nghiệm thu khi 0 sai lệch. Test: dòng thuộc nhóm review → `UNCERTAIN`, không bao giờ `MATCHED`; hồ sơ có điều kiện → yêu cầu xác minh; DB rỗng → `EngineError(DATASET_EMPTY)`; thiếu artifacts → `EngineError(ARTIFACTS_MISSING)`; `version` đổi → matcher dựng lại.
- Nghiệm thu: `python -m pytest tests/modeling -q` pass (có TC02–TC04 và TC06 trên dữ liệu DB).

### [x] T4.04 · Trang kết quả hoàn chỉnh — Tiên · Hạn 10/12 12:00
- Phụ thuộc: T4.03. Đọc trước: AGENTS.md mục 2 (quy tắc 1, 2, 5).
- Việc:
  1. `app/scanner/messages.py`: ánh xạ status và reason sang tiếng Việt. Nhãn: MATCHED → "Khớp hồ sơ thu hồi"; NOT_MATCHED → "Chưa thấy trong dữ liệu đã thu thập"; UNCERTAIN → "Cần xác minh". Không dùng chữ "an toàn" cho NOT_MATCHED.
  2. Hiển thị: lý do, bảng evidence (số văn bản, URL dạng link, locator, phạm vi, điều kiện), ứng viên gần đúng, trường cần kiểm tra, thông điệp bắt buộc với ngày hoặc phiên bản dữ liệu thật.
  3. UNCERTAIN: nút "Xác minh lại" (về trang review) và "Nhập tay". Lỗi kỹ thuật: trang lỗi riêng, không có nhãn nào trong ba trạng thái.
  4. Cờ xác nhận lấy từ thao tác người dùng, không đặt True trong code.
- Nghiệm thu: `python -m pytest tests/scanner -q` (với mock: cả ba trạng thái và trang lỗi hiển thị đúng; thông điệp bắt buộc có mặt; không có chuỗi "an toàn" ngoài thông điệp đó).

### [x] T1.05 · 20–30 ảnh thật và nhãn tay — Hội · Hạn 10/12 12:00
- Phụ thuộc: không. Đọc trước: `data/eval/mini_e2e/README.md`.
- Việc: chụp 20–30 ảnh bao bì thật (ít nhất 5 ảnh có số lô phun mực hoặc dập nổi, ít nhất 3 ảnh mờ hoặc lệch), không có người hay thông tin cá nhân; đặt vào `data/eval/mini_e2e/images/` (đã gitignore); điền `data/eval/mini_e2e/labels.csv` từ mẫu `labels_template.csv` (quy tắc gán nhãn trong README cùng thư mục; mã lô là chuỗi); viết `data/eval/mini_e2e/validate_labels.py` kiểm đủ cột, giá trị `quality` ∈ clear|blur|tilt và `print_type` ∈ printed|inkjet|embossed, mã lô đọc `dtype=str`, trùng tên ảnh, tệp ảnh có tồn tại, và đếm số ảnh theo `quality` và `print_type`.
- Nghiệm thu: `python data/eval/mini_e2e/validate_labels.py` thoát mã 0, in số ảnh theo `quality` và `print_type`, và xác nhận có ≥ 5 ảnh inkjet hoặc embossed, ≥ 3 ảnh blur hoặc tilt, tổng 20–30 ảnh.

### [~] T1.06 · Research: EDA và đánh giá M0–M2 — Hội · Hạn 10/12 16:00
- Phụ thuộc: T1.04, T2.04. Đọc trước: `artifacts/README.md`.
- Việc: `/research/eda/` (EDA kho thu hồi, EDA ảnh và nhãn) và `/research/evaluation/` (bảng M0–M2: TP, FP, TN, FN, AP, AN, Precision, Recall, F1, FPR, FNR, Coverage; chú thích E2 và E4). Chỉ đọc artifacts có sẵn, không tính lại trong request. Thiếu số OCR hoặc end-to-end thì hiển thị "chưa có số liệu", không tạo số.
- Nghiệm thu: `python -m pytest tests/research -q` (TC10: số trên trang khớp tệp metrics; thiếu tệp thì trang vẫn 200 và báo thiếu); mở PR trước 17:00.

### [x] T4.05 · Trang chủ, tra cứu thủ công, danh mục — Tiên · Hạn 10/12 16:00
- Phụ thuộc: T3.06, T4.03. Đọc trước: `app/recalls/repository.py`.
- Việc:
  1. Trang chủ: hướng dẫn ba bước, phạm vi snapshot (ngày và số dòng lấy từ dataset thật), nguồn.
  2. `/lookup/`: nhập tên và mã lô, ba ô xác nhận do người dùng chọn, gọi `decide(fields, corrections, confirmations, dataset, input_source="MANUAL")` (tham số keyword-only, hợp đồng v0.2 mục 4) cùng quy tắc M2, dùng chung trang kết quả.
  3. `/catalog/` (tìm và lọc theo tên, mã lô, nguồn) và `/catalog/<id>/` qua read service của Tây.
- Nghiệm thu: `python -m pytest tests/scanner -q` (TC05: nhập tay và sửa trường không chạy lại OCR); mở PR trước 17:00.

### [~] T3.07 · Cổng 2: review chéo và merge — Tây · Hạn 10/12 18:00
- Phụ thuộc: mọi PR 10/12 mở trước 17:00. Đọc trước: AGENTS.md mục 7.
- Việc: review chéo (TV3 và TV1); merge `main` theo thứ tự skeleton → DB và engine → scanner và research; chạy `RECALLLENS_ENGINE=real RECALLLENS_DATASET=db` với snapshot thật đã import; chạy checklist dưới; tag `gate2-ok`.
- Nghiệm thu (Cổng 2):
  - [ ] Điện thoại → OCR → xác nhận → DB thật → kết quả (luồng đã chạy đủ trên máy chủ với engine thật, 13/13; còn chạy từ điện thoại thật qua LAN)
  - [x] Admin đăng nhập, import chạy, khách bị chặn khỏi admin
  - [x] `/research/` hiển thị đúng (trả 200; nội dung T1.04, T1.06 chưa xong)
  - [x] `python -m pytest -q` pass trên `main` (`b7abde0`, clone sạch: 307 passed)
  - [x] `docs/KNOWN_ISSUES.md` đã cập nhật (KI-08)

### [ ] T2.08 · Chạy mini-test lần 1 — Kim · Hạn 10/12 20:00
- Phụ thuộc: T1.05, T2.07. Đọc trước: `data/eval/mini_e2e/README.md`.
- Việc: viết `src/evaluation/e2e_mini.py`: đọc `labels.csv` và ảnh, chạy `extract_images` rồi `decide`, ghi `artifacts/metrics/e2e_mini_v1/results.jsonl` và `summary.json`. Tóm tắt gồm: tỷ lệ trích đúng tên, số lô, ngày (so khớp chuỗi chính xác, ghi rõ n; so khớp có chuẩn hóa chỉ để báo thêm, không tự sửa dữ liệu); phân bố ba trạng thái ở kịch bản "người dùng chấp nhận nguyên OCR" (`confirmations` đặt True, ghi rõ đây là mô phỏng) và kịch bản không xác nhận; thời gian lần đầu và các lần sau (median, p95, n; với n nhỏ p95 xấp xỉ giá trị lớn nhất); danh sách ca lỗi. Không ghi đè artifacts DSC.
- Nghiệm thu: `python src/evaluation/e2e_mini.py --labels data/eval/mini_e2e/labels.csv` tạo `summary.json` có `n`, tỷ lệ theo trường, phân bố trạng thái, thời gian; thoát mã 0; `python -m pytest tests/evaluation -q` pass.

### [~] T1.07 · SYSTEM_DESIGN.md và khung báo cáo — Hội · Hạn 10/12 21:00
- Phụ thuộc: T3.03 (models), T3.07. Đọc trước: `app/recalls/models.py`, `docs/APP_INTEGRATION.md`.
- Việc: `docs/SYSTEM_DESIGN.md` gồm các khối Mermaid: Activity và Sequence của luồng A (nhận diện từ ảnh), luồng B (quản trị hồ sơ), luồng C (nghiên cứu); sơ đồ kiến trúc; ERD lấy từ `app/recalls/models.py` thật. Thêm khung báo cáo ngắn: bài toán → yêu cầu → thiết kế → giải pháp AI → triển khai và giao diện → kiểm thử và kết quả mini-test → giới hạn và hướng phát triển.
- Nghiệm thu: lệnh sau in `True`:
  `python -c "import re;t=open('docs/SYSTEM_DESIGN.md',encoding='utf-8').read();m=open('app/recalls/models.py',encoding='utf-8').read();c=re.findall(r'^class (\w+)\(',m,re.M);print(t.count(chr(96)*3+'mermaid')>=5 and all(x in t for x in c if x[0].isupper()))"`

---

## Nhật ký bằng chứng

| Task | Thời điểm | Lệnh | Kết quả | Git SHA |
| --- | --- | --- | --- | --- |
| T2.01 | 09/12 07:10 | `python scripts/smoke_env.py` (venv Python 3.14.0, Windows 11) | `SMOKE: PASS`, thoát 0; mọi gói bắt buộc import được; OCR đọc "0725" trên ảnh tổng hợp; khởi tạo ~1.9 s, OCR ~1.1–1.7 s | 0c73210 (chưa commit) |
| T2.01 | 09/12 07:12 | `python scripts/smoke_env.py --image <ảnh tổng hợp 4000×3000> --runs 3` | `SMOKE: PASS`; lần đầu 3.27 s, sau 2.62 s. Ảnh bao bì thật: chưa đo (chưa có ảnh) | 0c73210 (chưa commit) |
| T2.01 | 09/12 07:13 | `python -m pytest -q --ignore=tests/webapp` | 18 passed; `tests/webapp` lỗi import có sẵn (conftest sai đường dẫn `src`), xem `docs/ENV.md` | 0c73210 |
| T2.02 + T3.01 | 09/12 07:40 | Đọc chữ ký bằng `inspect.signature`, trích mã state/reason từ `matching.py`, đọc header và đếm dòng `data/processed/*.csv` | `docs/APP_INTEGRATION.md` v0.1: 18 dòng bảng xác minh, 0 ô `?`; 3 trạng thái, 19 mã lý do, 62 cột; `record_id` duy nhất, không trùng giữa ba tệp. Còn chờ: Tây xác nhận mục 5. Không sửa `src/` | 7577ccc |
| T2.02 + T3.01 | 09/12 | Đọc `data/benchmark/matching_controlled.csv` (split, `source_record_id`, `scope_verified`); `PYTHONPATH=src python -m pytest -q tests/webapp` | v0.2 theo văn bản nhóm. Benchmark: 2.270 ca, split `test` 1.800 ca, chỉ tham chiếu 180 hồ sơ clean (0 review, 0 supplement), mọi ca `scope_verified=True`, nên cần ca bổ sung. `tests/webapp`: 26 passed khi có `src` trên path, xác nhận lỗi chỉ ở `conftest.py` (KI-02). Thêm `docs/KNOWN_ISSUES.md` (KI-01, KI-02). Không sửa `src/` | e258c27 |
| KI-02 | 09/12 | Sửa `tests/webapp/conftest.py` (`parents[1]` → `parents[2]`); `python -m pytest -q` | 44 passed, thoát 0 (trước đó: 1 error khi thu thập test). Kèm cập nhật mô tả T1.03, T3.03–T3.06, T4.03, T4.05 theo hợp đồng v0.2 (Claude, theo cho phép của Kim) | 9b8a5cf |
| T3.02 | 09/12 | `python -m pytest tests/test_smoke.py -q` (venv Python 3.12.8, Windows 11; máy này không có 3.14) | `/`, `/research/`, `/admin/login/` trả 200; settings đọc `.env`, `REPO_ROOT` trên `sys.path`, SQLite tại `REPO_ROOT/db.sqlite3`. Chưa commit, chưa push, chưa tag `skeleton-v0`; chưa thử từ clone sạch | 9902bb1 (chưa commit) |
| T3.03 | 09/12 | `python app/manage.py makemigrations --check`; `migrate`; `import_recalls --dry-run` | Không có thay đổi migration; dry-run: đọc/hợp lệ 227/227, 11/11, 48/48 (48 supplement mã lô rỗng đều hợp lệ), 0 lỗi; `docs/DATA_SCHEMA.md` đã viết | 9902bb1 (chưa commit) |
| T3.04 | 09/12 | `import_recalls --backup` rồi `import_recalls`; `python -m pytest tests/recalls -q` | Lần 1: tạo 286, version 0 → 1; lần 2: không đổi 286, version giữ 1; `load_recall_dataset()` → 227/11/48, `2026-12-06#1`, 62 khóa `str`, 170/7 mã lô bắt đầu bằng `0`. 24 test TV3 pass (TC07, hợp đồng 8.3: idempotent, `0001`, validation theo nhóm/scope, trùng, rollback, version). Chờ fixture T1.03 để đối chiếu `expected.json` | 9902bb1 (chưa commit) |
| T3.02–T3.04 | 09/12 | `pip install -r requirements.txt` (venv Python 3.12.8); `python -m pytest -q` | `pip check` không lỗi; 68 passed (44 test cũ + 24 test TV3), thoát 0 | 9902bb1 (chưa commit) |
| T3.02–T3.04 | 09/12 19:30 | Tạo `.venv` mới bằng Python 3.14.10 (`uv`); `pip check`; `pytest -q`; `manage.py check`; `makemigrations --check`; `import_recalls --dry-run`; `scripts/smoke_env.py` | `pip check` không lỗi; **69 passed** (44 cũ + 25 TV3); `import_recalls --dry-run` 227/11/48, 0 lỗi; `SMOKE: PASS` (OCR đọc `0725`, các lần sau median 0.88 s, model đã tải sẵn trong `.venv`) | 9902bb1 (chưa commit) |
| T3.05–T3.06 | 09/12 23:40 | `python -m pytest -q` (venv Python 3.14.10); `manage.py check`; `makemigrations --check --dry-run` | **83 passed** (44 cũ + 39 TV3: smoke, import, repository/cache, admin, accounts/TC08), 0 lỗi, 0 warning; `DataAdmin` group + `approve_recallrecord`, kiểm tra nghiệp vụ duyệt review→clean, recompute R1, `DatasetState.bump()` atomic, `list_records`/`get_record`/`get_dataset_state` + cache theo version. Chưa commit | 9902bb1 (chưa commit) |
| T3.02 | 09/12 20:00 | Worktree sạch từ commit skeleton: `migrate`; `runserver` (DEBUG=False, `--insecure`); GET `/`, `/research/`, `/admin/login/`; `python -m pytest -q` | 3 trang trả 200, không lỗi 500; pytest pass trên commit skeleton. Đẩy thẳng `main` và tag `skeleton-v0` (ngoại lệ T3.02). Stub `scanner/__init__.py`, `apps.py` giống hệt nhánh `feature/tv4-scanner` để giảm xung đột | tag `skeleton-v0` |
| T3.03 + T3.04 | 09/12 20:00 | Đẩy nhánh `feature/tv3-db-admin` (models, migration, `import_recalls`, `repository.py`, `tests/recalls`, `docs/DATA_SCHEMA.md`) | Chờ review (TV1) trước khi merge; T3.04 còn chờ fixture T1.03 để đối chiếu `expected.json` | nhánh `feature/tv3-db-admin` |
| T2.02 + T3.01 | 09/12 20:30 | Tây đọc `docs/APP_INTEGRATION.md` v0.2, tích ô xác nhận TV3 | Ô Tây đã tích; còn chờ Kim. Ghi chú gửi Kim: `record_id` thực tế có thêm tiền tố `VN-V…`; DB rỗng trả `empty#0` và ba danh sách rỗng để `decide` ném `DATASET_EMPTY` | nhánh `feature/tv3-db-admin` |
| T2.03 | 09/12 | `python -m pytest tests/modeling/test_fixtures.py -q`; `python -m pytest tests/modeling/test_app_api_mock.py -q`; `python -m pytest -q` | 25 passed (nghiệm thu, thoát 0); 19 passed; toàn repo 88 passed. 9 fixture trong `tests/fixtures/engine/` sinh từ mock (`generate.py`), test kiểm đồng bộ. Hằng số `DATASET_COLUMNS` khớp header 3 CSV thật; snapshot CSV thật qua `validate_dataset` (227/11/48). Mock trên `src/modeling/app_api_mock.py`, hợp đồng chung `src/modeling/app_contract.py` | 41e8fdf |
| T2.02 + T3.01 | 09/12 | Tích ô xác nhận v0.2 ở đầu `docs/APP_INTEGRATION.md` | Ô Kim (TV2): Kim tự tích. Ô Tây (TV3): Kim tích hộ, Tây chưa tự tích. Nghiệm thu T2.02 ghi "do chính Kim và Tây", nên task giữ `[~]` đến khi Tây xác nhận | 9f86ffb |
| T2.02 + T3.01 | 09/12 | Kim báo Tây đã xác nhận; đếm ô `?` trong `docs/APP_INTEGRATION.md` | Kim và Tây đã xác nhận v0.2; 0 ô `?`. Tick `[x]` | (commit kèm) |
| T3.06 — review TV1 (Hội) | 10/12/2026 | `.venv/Scripts/python.exe -m pytest tests/recalls -q`; `.venv/Scripts/python.exe -m pytest -q`; probe sửa Admin với cache đã nạp trên SQLite `:memory:`. Môi trường: Windows 11, Python 3.14.6, Django 6.1.4, pytest 9.2.0 | **PASS phần code T3.06**: `34 passed in 45.07s`; toàn suite `130 passed in 30.31s`, cả hai thoát 0. Hai lỗi review trước đã sửa: cache chỉ ghi sau commit ngoài cùng, không giữ snapshot rollback; adapter/catalog/detail/counts dùng chung bộ lọc R5. Test hợp đồng 62 khóa `str`, ô rỗng, số 0 đầu, R1, upsert/idempotency và rollback import pass. Probe Admin: expected version và dữ liệu mới sau sửa; observed `HTTP 302`, `2026-12-06#1` → `2026-12-06#2`, `batch_number=batch_key=0099A` — PASS. **Còn thiếu bằng chứng tích hợp**: HEAD chưa có `src/modeling/app_api.py` thật và `app/scanner/engine_client.py`; test guard/validator pass nhưng chưa xác nhận DB → `decide()` thật → UI cho review + `ALL_BATCHES` luôn `UNCERTAIN`, hoặc lỗi DB → `EngineError(DATASET_LOAD_FAILED)` → trang lỗi (Kim/TV2, Tiên/TV4). Chưa nghiệm thu clone sạch. Giữ T3.06 `[~]`; không sửa source/DSC, không commit/push trong lần ghi nhật ký này | `cdd7cca6722e1280126dcf18c28f9bbc791f9a23` (`main`, SHA được review) |
| T1.03 — triển khai TV1 (Hội) | 10/12/2026 | `.venv/Scripts/python.exe data/test_fixtures/import/verify.py`; `.venv/Scripts/python.exe -m pytest -q` (Windows 11, Python 3.14.6, Django 6.1.4, pytest 9.2.0) | **PASS nghiệm thu fixture**: 5 kịch bản, 15 CSV có header 62 cột trùng snapshot; `expected.json` định nghĩa độc lập và khớp từng bộ đếm/từng lỗi CLI dry-run. Observed đọc/hợp lệ/lỗi: `leading_zero` 2/2/0; `duplicates` 6/1/5; `bad_rows` 12/5/7; `same_name_diff_lot` 2/2/0; `o_vs_0` 2/2/0. Giữ `0001`, `0725`, phân biệt `O725`; review và supplement thiếu lô hợp lệ đúng scope; có ca `derived_error`, `scope_error`. SQLite tạm được migrate riêng, hash DB không đổi sau dry-run; không ghi snapshot/artifacts DSC hoặc DB ứng dụng. Toàn suite: `130 passed in 16.27s`, thoát 0. Có README và script tái kiểm tra. Chưa có PR/reviewer, chưa nghiệm thu clone sạch nên chưa đánh dấu `[x]`; không commit/push | `cdd7cca6722e1280126dcf18c28f9bbc791f9a23` (base main; fixture mới chưa commit) |
| T1.01 — triển khai TV1 (Hội) | 10/12/2026 | Lệnh kiểm FR của T1.01 trong PLAN bằng `.venv/Scripts/python.exe`; kiểm 7 Use Case, 12 NFR, liên kết nguồn và thông điệp; `.venv/Scripts/python.exe -m pytest -q` (Windows 11, Python 3.14.6, Django 6.1.4, pytest 9.2.0) | Đã đọc `docs/SPEC_SEED.md` do Hội bổ sung; viết `docs/REQUIREMENTS.md` v1: mục đích, P0/phần hoãn, tác nhân, 7 Use Case, 17 FR P0 + EV01, 12 NFR, R1–R6, ma trận FR với điều thể lệ và 5 nhóm tiêu chí Điều 8, giả định/giới hạn. **PASS nghiệm thu tài liệu**: expected `[]`/exit 0, observed `[]`/exit 0; kiểm cấu trúc/nguồn pass; toàn suite `130 passed in 46.14s`, exit 0. Ma trận dựa bản tóm tắt SPEC_SEED, không tự đặt trọng số; chưa xác minh thể lệ đầy đủ, lịch BTC hoặc luồng engine thật. Chưa PR/reviewer và clone sạch nên không tick `[x]`; không commit/push | `cdd7cca6722e1280126dcf18c28f9bbc791f9a23` (base main; tài liệu mới chưa commit) |
| T4.01 | 10/12 | `python -m pytest tests/scanner -q` (venv Python 3.14, Windows 11, `config.settings`, `RECALLLENS_ENGINE=mock`); `python app/manage.py runserver` (DEBUG, mock) rồi Playwright/Edge 360px trên `/`, `/scan/`, `/lookup/`, `/catalog/` | 57 passed (thoát 0), gồm `test_scanner_layout.py`: 7 route đúng đường dẫn PLAN, mỗi route 200 và dùng `base.html`, Bootstrap cục bộ (không CDN), token ở `tokens.css`, banner "DỮ LIỆU MÔ PHỎNG" chỉ khi `RECALLLENS_ENGINE=mock`. Kiểm tay 360px: `scrollWidth` = 360, không phần tử tràn, 0 lỗi console, 0 request ra ngoài; menu mở được bằng chạm. Test scanner chuyển từ `settings_dev` sang `config.settings` (xóa `settings_dev.py`, `urls_dev.py`). Còn lại cho T4.02/T4.03: `services.py` vẫn import `src` trực tiếp, chưa có `engine_client.py`/`messages.py` | (commit kèm) |
| T4.02 | 10/12 | `python -m pytest tests/scanner -q` (config.settings, `RECALLLENS_ENGINE=mock`); `python -m pytest -q` toàn repo; `runserver` (DEBUG, mock) rồi Playwright/Edge 360px: chọn 3 ảnh từ thư viện, thêm 2 ảnh camera (báo vượt 4, giữ 4), xóa 1, gửi → `/scan/review/<id>/` → chạm khung OCR điền số lô → Bổ sung ảnh → tick ba ô → kết quả | 89 test scanner pass, toàn repo 202 passed. Ảnh sai loại, quá lớn, quá số lượng bị từ chối (server, theo `RECALLLENS_MAX_IMAGES/MAX_IMAGE_MB`); ba ô xác nhận mặc định bỏ chọn và không bao giờ tự tick; sửa giá trị không còn bắt buộc tick và không bật cờ; ảnh tạm ở `RECALLLENS_TMP_DIR/<review_id>/` xóa khi hết TTL, khi lỗi, khi vượt 5 review/session; trạng thái review trong session. Trình duyệt 360px: không tràn ngang, 0 lỗi console, 0 request ra ngoài, kết quả MATCHED (dữ liệu mô phỏng, có banner). Thêm `app/scanner/engine_client.py` (nơi duy nhất import `src.modeling`, import lười `app_api`), bỏ `RECALLLENS_SCAN_TTL`/`OCR_VARIANT`, `verify.html` → `review.html`. **Chưa xong: chạy thử trên điện thoại thật** (task giữ `[~]`). Lệch so với mô tả: chụp thêm ảnh OCR lại toàn bộ ảnh vì hợp đồng chỉ có `extract_images`; ảnh tạm chưa xóa ngay sau khi có kết quả (còn cần khi bổ sung ảnh), chỉ xóa theo TTL | (commit kèm) |
| T4.03 | 10/12 | `python -m pytest tests/scanner -q` (config.settings, `RECALLLENS_ENGINE=mock`) | 98 test scanner pass. `app/scanner/engine_client.py` đã là nơi duy nhất import `src.modeling` (từ T4.02): chọn `app_api`/`app_api_mock` theo `RECALLLENS_ENGINE`, `csv_dataset`/`recalls.repository` theo `RECALLLENS_DATASET`. Thêm `tests/scanner/test_scanner_engine_client.py` (8 ca): thiếu `app_api` → `ARTIFACTS_MISSING`; thiếu `csv_dataset` ở chế độ real → `DATASET_LOAD_FAILED` (không lén dùng dữ liệu mô phỏng); exception của `load_recall_dataset()` (db) → `DATASET_LOAD_FAILED`; exception lạ trong OCR → `OCR_FAILED`; `dataset_version()` không raise. Test view (T4.02) đã phủ 5–6 mã `EngineError` → trang lỗi ERROR, không bao giờ ra nhãn của 3 trạng thái. README ghi hướng dẫn LAN (`DJANGO_ALLOWED_HOSTS`, `runserver 0.0.0.0:8000`, tường lửa). **Chưa xong (giữ `[~]`)**: `src/modeling/app_api.py` và `csv_dataset.py` chưa có (T2.05, Kim) nên chưa chạy engine thật; chưa chụp ảnh Cổng 1 vào `docs/evidence/gate1/` (cần điện thoại thật qua LAN với engine thật; không tạo ảnh giả). Trang kết quả vẫn là bản đầy đủ từ T4.02 (status, reason, evidence), T4.04 sẽ hoàn thiện | (commit kèm) |
| T4.04 | 10/12 | `python -m pytest tests/scanner -q` (config.settings, `RECALLLENS_ENGINE=mock`); Playwright/Edge 360px trên kết quả MATCHED và UNCERTAIN (manual) | 116 test scanner pass. `presentation.py` đổi tên thành `messages.py` (nơi duy nhất ánh xạ status/reason → tiếng Việt). Nhãn: MATCHED "Khớp hồ sơ thu hồi", NOT_MATCHED "Chưa thấy trong dữ liệu đã thu thập", UNCERTAIN "Cần xác minh". Trang kết quả: lý do, bảng evidence (số văn bản, link nguồn, vị trí, phạm vi, điều kiện), hồ sơ gần giống, trường cần kiểm tra, thông điệp bắt buộc kèm phiên bản dữ liệu thật; UNCERTAIN có nút "Xác minh lại" (về review) và "Nhập tay"; thẻ lỗi kỹ thuật có mã lỗi, không mang nhãn nào trong ba trạng thái. `test_scanner_result.py` (mock): ba trạng thái, bảng evidence, cột điều kiện, nút UNCERTAIN, 6 mã `EngineError` → thẻ ERROR, không có chuỗi "an toàn" ngoài thông điệp bắt buộc. Cờ xác nhận chỉ từ ô tick (test T4.02). 360px: scrollWidth 360, 0 lỗi console. Lưu ý: cột "Điều kiện" chỉ ghép giá trị có sẵn trong hồ sơ (NSX/HSD/quy cách/địa bàn), vì hợp đồng không có cột điều kiện riêng; tick `[x]` dù T4.03 còn `[~]` (chưa có engine thật), nghiệm thu T4.04 chạy bằng mock | (commit kèm) |
| T4.05 | 10/12 | `python -m pytest tests/scanner -q` (config.settings, `RECALLLENS_ENGINE=mock`) | 125 test scanner pass. Thêm `test_scanner_lookup.py` (9 ca): `/lookup/` đúng đường dẫn và cần CSRF; **TC05**: tra cứu tay và sửa trường trên review của tra cứu tay không gọi `extract_images` (`calls == 0`, `ocr_runs == 0`) và luôn `input_source="MANUAL"`; không tick thì không bao giờ MATCHED; mã lô "0001" giữ là `str`; trang chủ có 3 bước, số dòng và snapshot lấy từ dataset (không hardcode); danh mục đọc qua `engine_client.load_dataset()`; lỗi dữ liệu ở trang chủ/danh mục/chi tiết hiện thẻ ERROR, không thành kết quả. Test danh mục cũ vẫn dùng snapshot thật (227/11/48 qua `real_dataset`). **Chưa xong (giữ `[~]`)**: T3.06 (read service của Tây) chưa có nên danh mục chưa đọc qua read service; hiện đọc qua `load_dataset()` theo `RECALLLENS_DATASET` (có TODO T3.06 trong `services.py`). Chưa mở PR | (commit kèm) |
| T1.02 — triển khai TV1 (Hội) | 10/12/2026 | `.venv/Scripts/python.exe -m pytest tests/research -q`; `.venv/Scripts/python.exe -m pytest -q`; `git diff --check` (Windows 11, Python 3.14.6, Django 6.1.4, pytest 9.2.0) | **PASS phần triển khai T1.02**: 4 route Research kế thừa `base.html` TV4, `nav_active=research`; `ArtifactResult` cho JSON/CSV/list_files, giữ chuỗi/ô rỗng/số 0 đầu; nguồn thiếu/hỏng vẫn trả 200 và lý do/đường dẫn. Endpoint hình chỉ nhận PNG/JPEG/WebP có thật trong figures, kiểm nội dung và chặn traversal/đích resolved ra ngoài. Chart.js 4.5.1 + MIT lưu cục bộ có nguồn/hash; chưa vẽ biểu đồ giả. Expected: trang thiếu dữ liệu 200, traversal `..%2f..%2fsettings.py` 404; observed đúng. Test riêng `48 passed in 3.31s`; toàn suite lần đầu 1 lỗi cleanup test response, đã sửa; lần cuối **`303 passed in 56.58s`**, exit 0; diff check pass. Không sửa layout TV4, settings, src, snapshot/artifacts. T1.04/T1.06 còn chờ, ghi KI-03. Theo yêu cầu Hội, cập nhật T1.01/T1.02/T1.03 từ `[ ]` sang `[~]`: đã triển khai/kiểm thử, chưa có bằng chứng reviewer và clone sạch; các trạng thái khác giữ nguyên, T3.06 vẫn `[~]`. Chưa kiểm tay trình duyệt/điện thoại ở lần này; không commit/push | `42eccb151e10658e0f27593214b8e8d47d9c7170` (base main sau merge TV4; thay đổi chưa commit) |
| T2.04 | 10/12 | Lệnh nghiệm thu T2.04; biến thể `rglob` trên `artifacts/figures`, `artifacts/metrics`, `data/benchmark`; kiểm khóa chính bằng pandas (`dtype=str`) | In `[]`, thoát 0; biến thể đệ quy: 119 tệp, 0 thiếu; 26 bảng và 2 JSONL không trùng khóa. Phát hiện ghi vào README: `metrics/ocr/` chưa hoàn tất (61 lượt, 16 ảnh dev, không có summary), `ocr_smoke_10` chỉ là smoke test, ViFoodLabel có 0 nhãn mã lô, 2 mẫu audit chưa điền. Không sửa nội dung tệp artifacts nào | 40d961f (chưa commit) |
| T4.05 (đợt 2) | 10/12 | `git merge origin/main` (xung đột duy nhất `docs/KNOWN_ISSUES.md`, giữ KI-01..03 và KI-05, sắp theo số); `python -m pytest -q` toàn repo; `python -m pytest tests/scanner -q` | Toàn repo pass; scanner 129 passed. Trang chủ và `/catalog/`, `/catalog/<id>/` đọc qua `recalls.repository` (`list_records`, `get_record`, `get_dataset_state`), bỏ TODO T3.06 trong `services.py`; không còn đọc qua `engine_client.load_dataset()`. Nạp dòng rút gọn theo `version_tag` rồi tìm/lọc nhiều giá trị trong bộ nhớ (`list_records` chỉ lọc một giá trị, `icontains` không gập hoa/thường có dấu). DB rỗng → `DATASET_EMPTY`, exception → `DATASET_LOAD_FAILED`; `/catalog/<số>/` không tra theo khóa chính. Test danh mục dùng `catalog_db` (nhập snapshot thật bằng `import_recalls`). Lệch: danh mục phụ thuộc DB đã import, kể cả khi `RECALLLENS_ENGINE=mock`; "cùng lô"/"cùng tên" so chuỗi gốc (`list_records` không có `batch_key`/`product_key`). Tick `[x]`; PR chưa mở | (commit kèm) |
| T2.05 | 10/12 | `python -m pytest tests/modeling -q` (nghiệm thu, Windows 11, Python 3.14.0); `python -m pytest -q`; OCR thật qua `app_api.extract_images` trên ảnh tổng hợp; 5 ca `docs/DEMO_SCRIPT.md` qua `app_api.decide` + `csv_dataset` | **96 passed**, thoát 0 (51 test mới: 45 hành vi wrapper 8.2 + hồi quy `analyze_images` 3 ca, 6 contract 8.1 trên CSV 227/11/48, `csv-2026-12-06`). Toàn repo: 341 passed, 7 failed ở `tests/scanner` (KI-05); với bản vá đề xuất cho `engine_client` (thử trên bản sao): 348 passed. OCR thật: lần đầu 3,03 s (gồm nạp model), lần sau 1,00 s; đọc đúng `0725` nhưng nhãn "Số lô" thành "Só lô" nên trường mã lô `MISSING` (KI-04). Demo: VN-B015 `MATCHED`; `60010017A1` `NOT_MATCHED`; `O725` `UNCERTAIN NEAR_CANDIDATES_VERIFY`; BAVEGATO `UNCERTAIN SOURCE_REVIEW_REQUIRED`; VN-S001 `MATCHED ALL_BATCHES_SCOPE_VERIFIED` | fa2f5ba (chưa commit) |
| T2.05 (đợt 2) | 10/12 | `git merge origin/feature/tv4-scanner` (xung đột chỉ ở `PLAN.md`, `docs/KNOWN_ISSUES.md`: giữ dòng hai bên; KI-05 giữ dòng của Tiên vì cùng vấn đề và đã sửa); `python -m pytest tests/modeling -q`; `python -m pytest -q`; `engine_client` với `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=csv` (script tạm, `empty_fields()` + sửa tay, `MANUAL`) | Nghiệm thu **96 passed**; toàn repo **352 passed**, thoát 0 (hết 7 fail KI-05). Qua `engine_client`: `load_dataset()` → `csv-2026-12-06` 227/11/48, `dataset_version()` cùng giá trị; `Nestlé NAN OPTIPRO PLUS 2 800g`/`51700017C2` → `MATCHED EXACT_IDENTITY_BATCH_SCOPE`; `/60010017A1` → `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT`; thiếu chữ "Nestlé" trong tên + `51700017C2` → `UNCERTAIN`. Ghi chú: `to_query` cần đủ khóa trường (`KeyError` nếu thiếu); scanner luôn truyền `empty_fields()` nên không ảnh hưởng. Chưa mở PR | 6dedcd6 (T2.05, đã push `feature/tv2-engine`) |
| T3.04–T3.06 | 10/12 18:25 | Clone sạch `origin/main` `b7abde0` → `uv venv -p 3.14` → `uv pip install -r requirements.txt` → `migrate` → `makemigrations --check` → `import_recalls --dry-run` → `import_recalls --backup` → `import_recalls` | Gói tương thích; 0 migration chờ; dry-run 227/11/48 hợp lệ, 0 lỗi; lần 1 tạo 286, version 0 → 1, có bản sao lưu; lần 2 không đổi 286, version giữ 1 | b7abde0 |
| T3.04 | 10/12 18:30 | `import_recalls --dry-run --json --data-dir data/test_fixtures/import/<kịch bản>` so với `expected.json` (T1.03); `python data/test_fixtures/import/verify.py` | 5/5 kịch bản (`leading_zero`, `duplicates`, `bad_rows`, `same_name_diff_lot`, `o_vs_0`) khớp đúng số đếm theo tệp và mã lỗi theo `record_id`; `verify.py`: PASS, thoát 0 | b7abde0 |
| T3.05 | 10/12 18:30 | `python -m pytest tests/recalls tests/accounts -q` (clone sạch) | 38 passed (TC08: khách bị chuyển tới đăng nhập ở `/admin/`, vẫn vào `/` và `/lookup/`; sửa hồ sơ tăng version). Chưa có reviewer ghi trên PR #4 | b7abde0 |
| T3.07 | 10/12 18:35 | Clone sạch: `python -m pytest -q`; probe Cổng 2 qua Django test client với `RECALLLENS_ENGINE=real RECALLLENS_DATASET=db DJANGO_DEBUG=False` | 307 passed. Probe 17/18: dữ liệu qua `engine_client.load_dataset()` bằng đúng CSV theo `record_id` (227/11/48, 62 khóa `str`, 170/7 mã lô số 0 đầu, `2026-12-06#1`); lỗi DB → `DATASET_LOAD_FAILED`; `/lookup/` với engine thật trả 503 trang lỗi, không có nhãn trạng thái; `/`, `/lookup/`, `/catalog/`, `/catalog/VN-B001/`, `/research/`, `/admin/login/` trả 200; khách vào `/admin/` bị chuyển đăng nhập. FAIL duy nhất: thiếu `src/modeling/app_api.py` (T2.05) → `ARTIFACTS_MISSING` (KI-06). Chưa tag `gate2-ok` | b7abde0 |
| T3.07 | 10/12 19:50 | Review chéo T2.05 (`src/modeling/app_api.py`, `csv_dataset.py`): đọc code, đối chiếu hợp đồng v0.3; merge thử `origin/main` + `origin/feature/tv2-engine` (không xung đột code); `python -m pytest -q`; `migrate` + `import_recalls`; probe Cổng 2 qua Django test client với `RECALLLENS_ENGINE=real RECALLLENS_DATASET=db DJANGO_DEBUG=False`, rồi `RECALLLENS_DATASET=csv` | **352 passed**. Import: tạo 286, version 0 → 1. Probe real + db **13/13**: engine là `src.modeling.app_api`; dữ liệu DB 227/11/48, version `2026-12-06#1`; tra cứu tay VN-B001 tên + lô + phạm vi đã xác nhận → `MATCHED` (`EXACT_IDENTITY_BATCH_SCOPE`), có nguồn; cùng tên, lô `ZZ9999` → `NOT_MATCHED` (`VERIFIED_LOT_ABSENT_FROM_SNAPSHOT`) kèm thông điệp bắt buộc ngày 06/12/2026; chưa xác nhận gì → `UNCERTAIN`; hồ sơ review VN-BN11-008 xác nhận đủ → `UNCERTAIN` (`SOURCE_REVIEW_REQUIRED`), không bao giờ `MATCHED`. OCR thật: ảnh tổng hợp (tên, `LOT: 51240017A1`, HSD) → `/scan/` 302 trong 2,9 giây → OCR điền đúng số lô, không ô xác nhận nào tick sẵn → người dùng sửa tên, tick → `MATCHED`. Real + csv: cùng kết quả, version `csv-2026-12-06`. Phát hiện KI-09 (nhãn "Só lô" mất dấu). Chưa chạy trên điện thoại thật; chưa tag `gate2-ok` | merge |
| T4.03 | 10/12 | Điện thoại thật qua LAN (`runserver 0.0.0.0:8000`, `http://192.168.1.4:8000/`, Wi-Fi Private, `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=csv`, `csv-2026-12-06`): chụp một ảnh bao bì thật → thấy trường OCR → xác nhận → nhận kết quả; `python -m pytest tests/scanner -q`; `python -m pytest -q` (sau merge `origin/main` và `origin/feature/tv2-engine` 6dedcd6) | **Cổng 1 qua.** Điện thoại nhận được một trong ba trạng thái: `UNCERTAIN` (`MISSING_OR_UNVERIFIED_PRODUCT`, tên chưa xác nhận), thẻ kết quả có thông điệp bắt buộc kèm ngày 06/12/2026. Ảnh chụp màn hình (chỉ giao diện, mỗi ảnh < 1 MB, không có ảnh upload/gốc): `docs/evidence/gate1/01_scan.png`, `02_review.png`, `03_result.png`. Kiểm engine qua `engine_client` bằng ảnh tổng hợp: OCR đọc đúng số lô, hai ngày; CSV nạp 227/11/48. 129 test scanner pass, 352 test toàn repo pass, 0 fail. Phát hiện: OCR trên bao bì thật trả nhiều chữ thừa (ghi KI-10, owner Kim; TV4 xem lại hiển thị OCR thô); không sửa `src/`. Lệch: quá hạn 09/12 21:00 (chạy 10/12 ~19:58) | 6c3892f (cây mã đã chạy Cổng 1) |
| T4.02 (đóng) | 10/12 | Điện thoại thật qua LAN trong Cổng 1 (T4.03): upload/chụp ảnh → review → xác nhận → kết quả | Nghiệm thu bằng engine thật trong Cổng 1, xem `docs/evidence/gate1/` (`01_scan.png`, `02_review.png`, `03_result.png`). Luồng điện thoại với engine thật bao trùm điều kiện "với mock" của T4.02; phần test (`python -m pytest tests/scanner -q`) đã pass từ lần ghi trước. Tick `[x]` theo quyết định của Tiên | acbaec4 |
| T2.06 | 10/12 | Mô phỏng Cổng 1 trên máy dev: pytest + Django test client, `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=csv`, RapidOCR thật, 2 ảnh nhãn tổng hợp (Arial: 1200×700 JPEG; 3024×4032 lưu nằm ngang 4032×3024 kèm EXIF Orientation=6), tải lên `/scan/` → review → xác nhận 3 ô → kết quả (script tạm, không commit); `python -m pytest tests/modeling -q`; `python -m pytest -q` (Windows 11, Python 3.14.0) | Trước sửa: OCR đọc "Só lô: 51700017C2" nên số lô `MISSING` (KI-04); sau khi người dùng nhập tay và xác nhận vẫn `MATCHED` VN-B015. Sau sửa: số lô `AVAILABLE 51700017C2`, NSX/HSD đúng, tên `SUGGESTED`, quy cách vẫn `MISSING` (OCR đọc sai chữ "luęng"); kết quả `MATCHED` VN-B015. Thời gian tải lên + OCR: 2,33 s (ảnh 1200 px, gồm nạp model), 2,89 s (ảnh 12 MP). Ảnh EXIF 6 đọc đúng (`variants()` đã `exif_transpose`). Kiểm mã: mọi reason/state engine sinh ra đều có trong `scanner/messages.py`. Sửa: thêm `restore_label_marks`/`extract_app` trong `src/modeling/extraction.py` (không đổi `extract`, nên số DSC giữ nguyên), `app_api.extract_images` dùng `extract_app`, trả `ocr_lines` gốc. Test mới `tests/modeling/test_extraction_labels.py` (29 ca: nhãn biến thể, không đổi O/0 I/1 và số 0 đầu, "Solo"/"Số lượng" không thành nhãn, `extract` cũ vẫn `MISSING`). **125 passed** (modeling); toàn repo **381 passed**. Chưa có Cổng 1 trên điện thoại thật nên giữ `[~]` | 6dedcd6 (base; chưa commit) |
| T4.06 | 10/12 | `python -m pytest -q` toàn repo; thử lại trên điện thoại thật qua LAN (`runserver 0.0.0.0:8000`, `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=csv`, ảnh Acecook) sau khi T2.06 (Kim) vào `main` | 403 passed, 0 fail (thêm `tests/scanner/test_scanner_review_unparsed.py`: 9 ca, 5 ca fail khi gỡ phần sửa). Trên điện thoại (22:36): tên không còn dòng ngày; NSX điền từ `27 10 26 B2` (tick xác nhận vẫn bỏ chọn); kết quả `UNCERTAIN MISSING_OR_UNVERIFIED_PRODUCT`. KI-10 đóng. Ca chip `REVIEW_UNPARSED` không xuất hiện trên ảnh này (NSX đọc cùng dòng), được phủ bằng test. HSD "Không thấy": chưa rõ OCR không đọc được dòng HSD hay đọc được nhưng không trích xuất, ghi KI-11 để báo Kim. Ảnh: `docs/evidence/gate1/04_review_after_ki10.png`, `05_result_after_ki10.png`. Đổi nhãn badge `REVIEW_UNPARSED` thành "Thấy nhãn, chưa đọc được giá trị" (giữ theo Tiên). PLAN.md chưa có mục T4.06 riêng (kế hoạch 11/12), chỉ ghi Nhật ký | 749e68d |
| T2.06 (đợt 2) | 10/12 22:30 | Merge `origin/main` (`b3ee815`) vào `feature/tv2-engine` (xung đột chỉ ở bảng `PLAN.md`: giữ dòng hai bên, dòng T2.05 đợt 2 giữ bản SHA `6dedcd6`); `python -m pytest tests/modeling -q` (nghiệm thu, Windows 11, Python 3.14.0); `python -m pytest tests/evaluation -q`; `python -m pytest -q`; so `extract` của nhánh với `extract` của `origin/main` trên 86 lượt OCR đã lưu; `python -m src.evaluation.extraction_diff --out artifacts/metrics/extraction_app_v1`; OCR thật qua `app_api.extract_images` trên ảnh tổng hợp | Nghiệm thu **134 passed**; evaluation 5 passed; toàn repo **394 passed**. `extract` (DSC) giống hệt `main`: 0 dòng khác trên 86 lượt. `extract_app` so với `extract`: 82 trường khác; 8 trường mới `AVAILABLE` đều là `package_size`/`manufacturer`, không trường số lô hay ngày nào; nhãn ngày được nhận nhưng giá trị ra `REVIEW_UNPARSED`/`REFERENCE_ONLY`/`RELATIVE_DURATION`. OCR thật (trước khi gộp, cùng logic nhãn): "Só lô: 51240017A1" → `AVAILABLE`; lần đầu 5,12 s (gồm khởi tạo OCR), lần sau 1,19 s. Chưa chạy lại trên điện thoại với bản này | (commit kèm) |
| T2.07 | 11/12 08:15 | `python -m pytest tests/modeling -q` (nghiệm thu, Windows 11, Python 3.14.0); `python -m pytest -q`; xuất dataset từ `db.sqlite3` (`2026-12-06#1`) bằng `manage.py shell`, rồi `python -m src.evaluation.equivalence --db-json tmp/db_dataset.json --out artifacts/metrics/equivalence_csv_db_v1` | Nghiệm thu **148 passed** (thêm `test_db_dataset.py` 13 ca, `test_equivalence_csv_db.py` 1 ca); toàn repo **417 passed**. Trên DB test sau `import_recalls` thật: contract 8.1 pass trên adapter DB (227/11/48, 62 khóa `str`, 170/7 lô số 0 đầu); TC02 VN-B001 `MATCHED EXACT_IDENTITY_BATCH_SCOPE`; TC03 lô `ZZ9999` `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT`; TC04 `0725` `MATCHED`, `O725` chưa xác nhận lô `UNCERTAIN NEAR_CANDIDATES_VERIFY` (ứng viên VN-VP002), thiếu lô `UNCERTAIN MISSING_BATCH`, lô `AMBIGUOUS` `UNCERTAIN`, 11/11 dòng review không `MATCHED`; TC06 VN-S001 `ALL_BATCHES` có/không xác nhận phạm vi → `MATCHED`/`UNCERTAIN`, VN-S048 `CONDITIONAL` → `UNCERTAIN CONDITIONAL_SCOPE_REVIEW`; nguồn OCR thiếu cờ tên/lô không `MATCHED`; DB rỗng → `DATASET_EMPTY`; tắt VN-B001 + `bump` → version `#2`, matcher dựng lại, không còn `MATCHED`; `engine_client` với `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=db` ra `MATCHED`. `ARTIFACTS_MISSING` đã có test ở `test_app_api.py`. Tương đương CSV–DB trên DB thật: 1.967 ca, **0 sai lệch**, 43 s | fcbb437 (chưa commit) |
| T1.04, T1.06, T1.07 — Hội | 11/12/2026 | Windows, Python 3.14.6, Django 6.1.4. `python -m pytest tests/research -q`, TC10, Edge headless và lệnh Mermaid ở T1.07 | PASS: 57 test Research. Toàn suite `python -m pytest -q`: 426 passed in 59.16s sau khi sửa test đóng streaming response. Snapshot thực tế 227 clean + 11 review + 48 supplement = 286 bản ghi, gồm 47 ALL_BATCHES và 1 CONDITIONAL trong supplement. Bốn route HTTP 200 cả khi nguồn chính thiếu, active nội bộ đúng, bảng M0–M2/test và bảng chất lượng khớp CSV, các hình trả PNG. HTML do Django kết xuất với assets cục bộ được kiểm trên Edge ở viewport 390 và 1366 px: cả bốn trang không tràn ngang, hai biểu đồ Chart.js được khởi tạo ở cả hai kích thước. Nghiệm thu SYSTEM_DESIGN in True, có 8 sơ đồ. Kiểm tại cây làm việc, chưa có PR/reviewer và chưa thử clone sạch. | de6c3b6 (base main, chưa commit) |

## Blocker đang mở

| Task | Chờ ai | Cần gì | Ghi lúc |
| --- | --- | --- | --- |
| T2.02 + T3.01 | Tây (TV3) | ~~Tây tự xác nhận hợp đồng v0.2~~. Đã giải quyết 09/12: Kim và Tây đã xác nhận | 09/12 (cập nhật) |
| T2.02 + T3.01 | Cả nhóm | ~~Thống nhất 2 thay đổi so với code cũ~~. Đã giải quyết 09/12 bằng văn bản nhóm "Xác nhận hợp đồng tích hợp DSC – SSIIC" mục 3 | 09/12 07:40 |
| KI-02 | Cả nhóm | ~~Sửa `conftest.py`~~. Đã sửa 09/12 (44 passed). Còn lại: chỉ định chủ cho `tests/webapp`, `src/recallguard`, `app/streamlit_app.py` trong AGENTS.md mục 3 (nguồn: commit `92ebae9`, Tiên) | 09/12 |
| T3.03–T3.06 | Tây (TV3) | ~~Cập nhật mô tả task theo hợp đồng v0.2~~. Đã triển khai xong T3.03–T3.06 theo hợp đồng v0.2 (83 passed trên Python 3.14.10); còn chờ tích ô xác nhận v0.2, commit/PR và đối chiếu fixture T1.03 | 10/12 |
| T4.03, T4.05 | Tiên (TV4) | ~~Cập nhật mô tả task theo hợp đồng v0.2~~. Claude đã cập nhật 09/12 theo cho phép của Kim. Còn lại: Tiên đọc lại T4.03, T4.05 | 09/12 |
| T1.03 | Hội (TV1) | TV3 báo 2 mã lỗi mới của importer (`derived_error`, `scope_error`): khi tạo fixture cần tính lại 8 cột dẫn xuất (`product_key`, `batch_key`, `batch_candidate_key`, `manufacturer_key`, `package_key`, `manufacture_date_norm`, `expiry_date_norm`, `notice_date_norm`); gợi ý dùng `with_derived()` ở `tests/recalls/recall_fixtures.py` | 09/12 |
| T1.01 | Hội (TV1), nhóm cung cấp tài liệu | ~~Thiếu `docs/SPEC_SEED.md`, chưa có đầu vào cho SRS và ma trận thể lệ~~. Đã giải quyết 10/12/2026: Hội bổ sung file, TV1 đã viết `docs/REQUIREMENTS.md` v1 và chạy nghiệm thu pass. Ma trận dựa bản tóm tắt; đối chiếu văn bản thể lệ đầy đủ và xác nhận lịch BTC vẫn cần trước khi công bố | 10/12/2026 (cập nhật) |
| T4.01 | Hội (TV1), Tây (TV3) | Báo theo T4.01 việc 5: (TV1) template `research/*.html` kế thừa `app/templates/base.html` (khối `title`, `content`, `extra_head`, `extra_js`; đặt `nav_active = "research"`); trang `/research/` hiện là stub không kế thừa `base.html`. Navbar đã trỏ `research:index`. (TV3) scanner dùng session trong DB: cần `python app/manage.py migrate`; test scanner chạy trên `config.settings` nên cần `RECALLLENS_ENGINE=mock` (đã có trong `tests/conftest.py`). Không đổi gì ở settings | 10/12 |
| T4.02 | Tiên (TV4) | ~~Chạy thử trên điện thoại thật qua LAN~~. Đã chạy 10/12 trong Cổng 1 (T4.03) với engine thật thay vì mock: OCR → review → xác nhận → kết quả, ảnh ở `docs/evidence/gate1/`. T4.02 vẫn `[~]` chờ Tiên quyết tick | 10/12 (cập nhật) |
| T4.03 | Kim (TV2) | ~~T2.05 chưa có~~. 10/12: `app_api.py`, `csv_dataset.py` xong trên nhánh `feature/tv2-engine`, KI-05 đã sửa, đã merge thử trên nhánh, 352 passed; chờ PR vào `main`. Ghi chú gốc: T2.05: `src/modeling/app_api.py` (`extract_images`, `decide`, `MOCK_DATASET` không cần) và `src/modeling/csv_dataset.py` (`load_recall_dataset`) chưa có trên main. Khi có: đặt `RECALLLENS_ENGINE=real`, chạy Cổng 1 cùng Tiên (T2.06) trên điện thoại thật, lưu ảnh chụp màn hình vào `docs/evidence/gate1/` | 10/12 |
| T4.05 | Tây (TV3) | ~~T3.06: read service cho danh mục~~. Đã giải quyết 10/12: `list_records`, `get_record`, `get_dataset_state` có trên main; trang chủ và danh mục đã chuyển sang read service | 10/12 (cập nhật) |
| T1.02 / phối hợp T4.01 — TV1 cập nhật | Hội (TV1), Tây (TV3) | Phần TV1 kế thừa `base.html` và đặt `nav_active=research` đã triển khai, test pass trên base `42eccb1`. Giữ nguyên ghi chú lịch sử T4.01 và phần session/migrate thuộc TV3; chưa tick task hoàn thành khi thiếu review/DoD | 10/12/2026 |
| T2.05 | Tiên (TV4) | ~~KI-05~~. Đã giải quyết 10/12: Tiên sửa ở `7483745` (mock luôn `MOCK_DATASET`, cả `csv` lẫn `db`). Ghi chú gốc: KI-05: thêm `if is_mock(): return _engine().MOCK_DATASET` trong `app/scanner/engine_client.load_dataset()` trước khi import `csv_dataset` (đã thử: 348 passed). Quyết định cho `mock` + `db`. Merge trước hoặc cùng T2.05 để `main` không có test fail | 10/12 |
| T3.07 | Kim (TV2) | ~~Cổng 2 chặn bởi T2.05 (`src/modeling/app_api.py` chưa có)~~. Đã giải quyết 10/12: merge `feature/tv2-engine` (`6dedcd6`) vào `main`; probe real + db 13/13 (KI-08 đóng). Còn lại: chạy trên điện thoại thật qua LAN rồi tag `gate2-ok` | 10/12 19:50 |
| T2.06 | Tiên (TV4) | ~~Cổng 1 trên điện thoại thật~~. Đã giải quyết 10/12: chạy trong T4.03, ảnh ở `docs/evidence/gate1/`. Ghi chú gốc: Cổng 1 trên điện thoại thật qua LAN với `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=csv` (thêm IP LAN vào `DJANGO_ALLOWED_HOSTS`), chụp nhãn thật → review → xác nhận → kết quả; lưu ảnh chụp màn hình vào `docs/evidence/gate1/`. Phía engine đã sửa KI-04 trên `feature/tv2-engine` | 10/12 |
| T1.04 / T1.06 tích hợp menu | Đã xử lý | Menu desktop và mobile trong `app/templates/base.html` đều trỏ tới `research:index` và đánh dấu mục đang xem trên cả bốn trang Research. | 11/12/2026 |
| T1.06 chú thích E2/E4 | Hội và Kim | PLAN và REQUIREMENTS nhắc E2/E4 nhưng chưa tìm thấy nguyên văn chú thích trong tài liệu, notebook hoặc artifacts hiện có. Cần đoạn nguồn DSC để đối chiếu trước khi công bố. Mini E2E chờ summary.json của T2.08. | 11/12/2026 |
