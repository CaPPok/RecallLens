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

### [~] T2.02 + T3.01 · Chốt hợp đồng ba hàm — Kim, Tây · Hạn 08/12 23:59 (ghi vào tài liệu trước 09/12 09:00)
- Phụ thuộc: không. Đọc trước: `docs/APP_INTEGRATION.md`, `src/modeling/pipeline.py`, `matching.py`, `extraction.py`.
- Việc:
  1. Kim: đối chiếu bản nháp hợp đồng với code thật; điền bảng "Xác minh với code thật" (chữ ký `analyze_images`, hàm tạo và `match` của `RecallMatcher`, kiểu của `images`, danh sách mã state và mã reason có thật); sửa chỗ nháp lệch với code; nâng tài liệu lên v0.1.
  2. Tây: xác nhận định dạng `load_recall_dataset()` (danh sách dict đúng tên cột CSV đã xử lý, thêm `version`). Chưa biết tên cột: ghi "chờ T3.03".
  3. Hai người xác nhận bằng văn bản trong nhóm.
- Không sửa `src/` ở bước này.
- Nghiệm thu: bảng xác minh không còn ô `?`; commit chỉ gồm `docs/APP_INTEGRATION.md`.

---

## 09/12 (Thứ Tư)

### [ ] T3.02 · Django skeleton — Tây · Hạn 09/12 08:30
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

### [ ] T2.03 · Fixture ba trạng thái, mock engine, hợp đồng v0.1 — Kim · Hạn 09/12 10:00
- Phụ thuộc: T2.02. Đọc trước: `docs/APP_INTEGRATION.md` (mục Fixtures).
- Việc:
  1. Tạo `tests/fixtures/engine/`: `ocr_fields_matched.json`, `decision_matched.json`, `decision_not_matched.json`, `decision_uncertain_0725_o725.json`, `decision_uncertain_missing_batch.json`, `decision_uncertain_review_record.json`, `decision_uncertain_conditional.json`, `engine_error_ocr_failed.json`, `dataset_min.json` (nhóm clean, review, supplement nhỏ, gồm lô "0725" và "0001", `version` = `fixture-1`).
  2. Dữ liệu fixture phải rõ ràng là giả (tên "SẢN PHẨM MẪU A", số văn bản "VB-MẪU-001"); mọi decision mock có `"mock": true`.
  3. Tạo `src/modeling/app_api_mock.py` với cùng chữ ký `extract_images`, `decide` như hợp đồng. Quy tắc tất định theo `batch_number`: `0725` → MATCHED, `O725` → UNCERTAIN, `9999` → NOT_MATCHED, rỗng → UNCERTAIN thiếu mã, `ERR` → raise `EngineError`.
  4. Cập nhật `docs/APP_INTEGRATION.md` (liệt kê fixture thật đã có). Báo nhóm để TV4 và TV1 chạy mock.
- Nghiệm thu: `python -m pytest tests/modeling/test_fixtures.py -q` pass (test kiểm mỗi fixture đúng schema trong hợp đồng: `status` thuộc ba trạng thái, `batch_number` là `str`, `evidence` đủ khóa).

### [ ] T1.01 · SRS rút gọn, Use Case, ma trận thể lệ — Hội · Hạn 09/12 10:00
- Phụ thuộc: không. Đọc trước: `docs/SPEC_SEED.md`.
- Việc: viết `docs/REQUIREMENTS.md` (v1): mục đích; phạm vi P0 và phần hoãn (theo `SPEC_SEED.md` mục 3); tác nhân; Use Case (nhận diện từ ảnh, tra cứu thủ công, xem danh mục, đăng nhập admin, import hồ sơ, duyệt hồ sơ, xem Research); FR và NFR; ma trận FR ↔ Điều thể lệ ↔ 5 nhóm tiêu chí Điều 8; giả định và giới hạn.
- Nghiệm thu: lệnh sau thoát mã 0 và in `[]`:
  `python -c "import sys;t=open('docs/REQUIREMENTS.md',encoding='utf-8').read();m=[f'FR{n:02d}' for n in list(range(1,12))+[14,15,16,20,21,22] if f'FR{n:02d}' not in t];print(m);sys.exit(1 if m else 0)"`

### [ ] T4.01 · Layout chung, CSS responsive, route scanner — Tiên · Hạn 09/12 11:00
- Phụ thuộc: T3.02. Đọc trước: AGENTS.md mục 6.
- Việc:
  1. `app/templates/base.html`: viewport meta, khối `title`, `content`, `extra_head`, `extra_js`; thanh điều hướng (Trang chủ, Quét ảnh, Tra cứu, Danh mục, Nghiên cứu); chân trang có thông điệp phạm vi dữ liệu.
  2. Bootstrap tải về đặt ở `app/static/common/vendor/` (demo offline, không CDN). `static/common/css/tokens.css`: biến màu và cỡ chữ; ba trạng thái phân biệt bằng nhãn chữ và biểu tượng, không chỉ bằng màu.
  3. `app/scanner/urls.py`: `/` (home), `/scan/` (upload), `/scan/review/<review_id>/`, `/scan/result/<review_id>/`, `/lookup/`, `/catalog/`, `/catalog/<id>/`. Mỗi route có view tạm kế thừa `base.html`.
  4. Banner "DỮ LIỆU MÔ PHỎNG" hiển thị khi `RECALLLENS_ENGINE=mock`.
  5. Báo TV1 và TV3 để template của họ kế thừa `base.html`.
- Nghiệm thu: `python -m pytest tests/scanner -q` (mỗi route trả 200 và dùng `base.html`); kiểm tay: DevTools 360px không có thanh cuộn ngang.

### [ ] T1.02 · Khung app research — Hội · Hạn 09/12 12:00
- Phụ thuộc: T3.02, T4.01. Đọc trước: AGENTS.md mục 2 (quy tắc 7, 8).
- Việc:
  1. `app/research/`: `urls.py` (`/research/`, `/research/data-quality/`, `/research/eda/`, `/research/evaluation/`), `views.py`, `artifacts.py`, template `research/*.html` kế thừa `base.html`.
  2. `artifacts.py`: `load_json(rel)`, `load_csv(rel)` (đọc `dtype=str`), `list_files(subdir)`; trả về `ArtifactResult(status, data, path, message)` với `status` là `ok`, `missing` hoặc `invalid`; không ném lỗi ra view.
  3. Hình ảnh trong `artifacts/figures/` phục vụ qua một view `/research/figure/<name>` chỉ cho tên nằm trong danh sách tệp thật (chặn path traversal).
  4. Chọn một thư viện biểu đồ (mặc định Chart.js), đặt cục bộ ở `app/research/static/research/vendor/`. Không CDN.
  5. Thiếu artifacts: mọi trang vẫn trả 200 và hiện "chưa có dữ liệu" kèm đường dẫn tệp thiếu.
- Nghiệm thu: `python -m pytest tests/research -q` (các trang trả 200 khi thư mục artifacts rỗng; `/research/figure/..%2f..%2fsettings.py` trả 404).

### [ ] T2.04 · Danh mục artifacts cho Hội — Kim · Hạn 09/12 12:00
- Phụ thuộc: không.
- Việc: viết `artifacts/README.md`: bảng mọi tệp trong `artifacts/figures`, `artifacts/metrics`, `data/benchmark` (đường dẫn, nội dung, cách tạo, khóa chính của schema, snapshot). Chỉ đọc và mô tả, không sửa nội dung tệp.
- Nghiệm thu: lệnh sau in `[]`:
  `python -c "import pathlib as p;t=open('artifacts/README.md',encoding='utf-8').read();print([f.name for d in ('artifacts/figures','artifacts/metrics') for f in p.Path(d).glob('*') if f.is_file() and f.name not in t])"`

### [ ] T3.03 · Schema dữ liệu, models, import dry-run — Tây · Hạn 09/12 12:00
- Phụ thuộc: T3.02. Đọc trước: `data/processed/*.csv` (header và vài dòng), `docs/APP_INTEGRATION.md`.
- Việc:
  1. Đọc header ba tệp `recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv` (đọc `dtype=str`). Ghi `docs/DATA_SCHEMA.md`: tên cột, ý nghĩa, ví dụ không chứa dữ liệu cá nhân, cột nào là định danh nguồn ổn định. Không xác định được định danh ổn định thì DỪNG và hỏi; không tự tạo khóa từ tên + mã lô.
  2. `app/recalls/models.py` (đề xuất): `Product`, `RecallNotice`, `RecallRecord` (có `source_group` ∈ clean|review|supplement, `review_status`, `is_active`, `batch_number`, `batch_key` là `CharField`, ngày raw và chuẩn hóa, `recall_scope`, `geographic_scope`, `status_as_of_snapshot`, `version`), `ImportRun`, `DatasetState` (một dòng: `snapshot_label`, `version`, `updated_at`). Mọi cột `RecallMatcher` cần phải có (đối chiếu `DATA_SCHEMA.md`). `record_id` nguồn là unique.
  3. Migration. Lệnh `import_recalls` (`app/recalls/management/commands/import_recalls.py`) với `--dry-run`, `--data-dir`, `--backup`. Dry-run in, theo từng tệp: số dòng đọc, hợp lệ, trùng, lỗi nguồn, lỗi mã hoặc ngày; không ghi DB.
- Nghiệm thu: `python app/manage.py makemigrations --check` không báo thay đổi; `python app/manage.py migrate`; `python app/manage.py import_recalls --dry-run` in số dòng đọc khớp số dòng thật của CSV; `python -m pytest tests/recalls -q`.

### [ ] T1.03 · Bộ CSV kiểm thử import — Hội · Hạn 09/12 15:00
- Phụ thuộc: T3.03 (cần `docs/DATA_SCHEMA.md`). Đọc trước: `docs/DATA_SCHEMA.md`.
- Việc: tạo `data/test_fixtures/import/<kịch bản>/` với ba tệp đúng tên chuẩn (`recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv`; tệp không dùng chỉ có header). Header copy y hệt tệp thật. Kịch bản: `leading_zero` (lô "0001", "0725"), `duplicates` (trùng định danh nguồn), `bad_rows` (ngày sai, thiếu mã lô, thiếu nguồn), `same_name_diff_lot`, `o_vs_0` ("O725" cạnh "0725"). Dữ liệu rõ ràng là giả. Thêm `data/test_fixtures/import/expected.json` (theo kịch bản và theo tệp: số dòng đọc, hợp lệ, trùng, lỗi) và `README.md` mô tả.
- Nghiệm thu: mỗi CSV có header trùng tệp thật; mọi kịch bản có mục trong `expected.json`; sau T3.03, `python app/manage.py import_recalls --dry-run --data-dir data/test_fixtures/import/<kịch bản>` khớp `expected.json`.

### [ ] T2.05 · Wrapper engine và adapter CSV — Kim · Hạn 09/12 15:00
- Phụ thuộc: T2.02, T2.03. Đọc trước: `docs/APP_INTEGRATION.md`, `src/modeling/pipeline.py`, `matching.py`, `extraction.py`.
- Việc:
  1. `src/modeling/app_api.py`: `EngineError(code, message)` với code `INVALID_IMAGE`, `OCR_FAILED`, `DATASET_EMPTY`, `ARTIFACTS_MISSING`; `extract_images(images, variant="original")` → `{ocr_lines, fields}`; `decide(fields, corrections, confirmations, dataset)` → decision. Giữ `analyze_images` cũ nguyên hành vi.
  2. Engine OCR tạo lười một lần (singleton). `RecallMatcher` cache theo `dataset["version"]`.
  3. Giới hạn tối đa 4 ảnh, mỗi ảnh tối đa 10 MB (kiểm cả ở đây, không chỉ ở UI). Bảo toàn số 0 đầu mã lô. Lỗi kỹ thuật ném `EngineError`, không trả decision.
  4. `src/modeling/csv_dataset.py`: `load_recall_dataset_from_csv(data_dir)` → `{clean, review, supplement, version}` đọc `dtype=str`; `version` dạng `csv-<snapshot>`; không tự đặt snapshot mới.
  5. Unit test trong `tests/modeling/` dùng fixture T2.03; test hồi quy: `analyze_images` cũ cho cùng kết quả trên 2–3 ca.
- Nghiệm thu: `python -m pytest tests/modeling -q` pass.

### [ ] T1.04 · Research: Data Overview, Data Quality — Hội · Hạn 09/12 18:00
- Phụ thuộc: T1.02, T2.04. Đọc trước: `artifacts/README.md`.
- Việc: trang `/research/` và `/research/data-quality/`: ngày snapshot 06/12/2026; số dòng đếm trực tiếp từ `data/processed/*.csv` lúc chạy (kỳ vọng 227 clean, 11 review, 48 supplement gồm 47 toàn sản phẩm và 1 có điều kiện); mô tả tiền xử lý. Nguồn mô tả tiền xử lý là báo cáo DSC hoặc notebook; không có nguồn thì ghi "chưa có mô tả", không bịa. Mỗi hình có tiêu đề, đơn vị, nguồn.
- Nghiệm thu: `python -m pytest tests/research -q`; test so số đếm với 227, 11, 48 trên snapshot thật.

### [ ] T3.04 · Import thật và `load_recall_dataset()` v1 — Tây · Hạn 09/12 18:00
- Phụ thuộc: T3.03, T1.03. Đọc trước: `docs/DATA_SCHEMA.md`.
- Việc:
  1. `import_recalls` (không `--dry-run`): `transaction.atomic`; upsert theo định danh nguồn; tạo hoặc cập nhật `Product`, `RecallNotice`, `RecallRecord`; ghi `ImportRun`; tăng `DatasetState.version`. `--backup` sao chép `db.sqlite3` vào `backups/` trước khi ghi.
  2. Rollback toàn bộ khi lỗi nghiêm trọng (thiếu cột bắt buộc, lỗi IO, vi phạm ràng buộc DB). Dòng lỗi mềm (ngày sai, thiếu mã lô, thiếu nguồn) được bỏ qua và ghi vào `ImportRun.errors`.
  3. Nhóm review nhập với `review_status='needs_review'`; không có đường nào đưa dòng review vào nhóm clean khi import.
  4. `app/recalls/repository.py`: `load_recall_dataset()` → `{clean, review, supplement, version}`: danh sách dict đúng tên cột CSV đã xử lý, mã lô là `str`. `clean` và `supplement` chỉ lấy `is_active=True`; `review` lấy cả nhóm review (trừ `rejected`) vì nhóm này chỉ để yêu cầu xác minh.
- Nghiệm thu: import hai lần không nhân đôi bản ghi; số bản ghi theo nhóm khớp CSV (kỳ vọng 227, 11, 48); lô "0001" giữ nguyên; file lỗi nghiêm trọng không ghi gì; `python -m pytest tests/recalls -q` (có TC07).

### [ ] T4.02 · Upload, camera, preview, form xác nhận — Tiên · Hạn 09/12 18:00
- Phụ thuộc: T4.01, T2.03 (mock). Đọc trước: `docs/APP_INTEGRATION.md`.
- Việc:
  1. `scanner/upload.html`: hai nút, "Chụp ảnh" (`<input type="file" accept="image/*" capture="environment">`) và "Chọn từ thư viện" (cho chọn nhiều); xem trước ảnh, xóa, chụp lại, tối đa 4 ảnh; kiểm tra phía client (loại, ≤ 10 MB); trạng thái loading khi gửi; thông báo lỗi rõ.
  2. Phía server (Django Form): kiểm loại và nội dung ảnh bằng Pillow, kích thước, số lượng. Ảnh tạm lưu ở `tmp/uploads/<review_id>/`, xóa sau khi có kết quả hoặc sau TTL (`RECALLLENS_UPLOAD_TTL_MIN`). Không log ảnh.
  3. `scanner/review.html`: hiển thị từng trường (giá trị, trạng thái, ứng viên), cho sửa; ba ô xác nhận (tên, mã lô, phạm vi) mặc định bỏ chọn; nút "Bổ sung ảnh".
  4. Trạng thái review lưu trong session Django (fields, ocr_lines tối thiểu, đường dẫn ảnh tạm), không lưu DB, không lưu ảnh lâu.
  5. Chạy với `RECALLLENS_ENGINE=mock` cho đến khi T2.05 xong.
- Nghiệm thu: `python -m pytest tests/scanner -q` (ảnh sai loại, quá lớn, quá 4 ảnh bị từ chối; ba ô xác nhận mặc định bỏ chọn); chạy thử trên điện thoại thật với mock.

### [ ] T4.03 · Cổng 1: view scanner gọi engine thật — Tiên · Hạn 09/12 21:00
- Phụ thuộc: T4.02, T2.05. Đọc trước: `docs/APP_INTEGRATION.md`.
- Việc:
  1. `app/scanner/engine_client.py`: nơi duy nhất import `src.modeling`. Chọn engine theo `RECALLLENS_ENGINE` (`real` → `app_api`, `mock` → `app_api_mock`) và dữ liệu theo `RECALLLENS_DATASET` (`csv` → `csv_dataset`, `db` → `recalls.repository`).
  2. View: gửi ảnh → `extract_images` → trang review; gửi review → ghép `corrections` và `confirmations` từ thao tác người dùng → `decide` → trang kết quả. Bắt `EngineError` và hiển thị trang lỗi riêng.
  3. Trang kết quả ở bước này hiển thị thô: status, reason, danh sách evidence.
  4. Thử trên điện thoại thật: `python app/manage.py runserver 0.0.0.0:8000`, thêm IP LAN vào `DJANGO_ALLOWED_HOSTS`, kiểm tra tường lửa.
- Nghiệm thu (Cổng 1): điện thoại thật qua LAN chụp một ảnh → thấy trường OCR → xác nhận → nhận một trong ba trạng thái; lưu ảnh chụp màn hình vào `docs/evidence/gate1/`; `python -m pytest tests/scanner -q` pass.

### [ ] T2.06 · Cổng 1: sửa lỗi phía engine — Kim · Hạn 09/12 21:00
- Phụ thuộc: T2.05. Việc: ngồi cùng Tiên chạy Cổng 1; sửa mọi lỗi phát sinh ở `src/` (kiểu dữ liệu ảnh, mã state, mã reason, thời gian khởi tạo OCR). Không sửa code của Tiên; cần đổi hợp đồng thì cập nhật `docs/APP_INTEGRATION.md` và báo nhóm.
- Nghiệm thu: Cổng 1 qua; `python -m pytest tests/modeling -q` pass.

---

## 10/12 (Thứ Năm)

### [ ] T3.05 · Django Admin và phân quyền — Tây · Hạn 10/12 10:00
- Phụ thuộc: T3.04. Đọc trước: `docs/DATA_SCHEMA.md`.
- Việc:
  1. Đăng ký `Product`, `RecallNotice`, `RecallRecord`, `ImportRun` trong `app/recalls/admin.py`. `RecallRecord`: `list_display`, `list_filter` (`source_group`, `review_status`, `is_active`, `recall_scope`), `search_fields` (tên sản phẩm, mã lô, số văn bản). `ImportRun` chỉ đọc.
  2. Nhóm quyền `DataAdmin` (CRUD các model recalls). Action trong Admin: "Vô hiệu hóa" và "Kích hoạt" (đặt `is_active`); "Duyệt đưa vào clean" cho dòng review (đặt `source_group='clean'`, `review_status='approved'`) chỉ cho người có quyền, không kích hoạt dòng mơ hồ.
  3. Mỗi lần sửa hồ sơ tăng `DatasetState.version` (signal hoặc `save_model`). Nhật ký tối thiểu dùng `LogEntry` có sẵn của Django Admin.
  4. Không đặt mật khẩu mặc định trong repo. README ghi: tạo admin bằng `python app/manage.py createsuperuser`.
- Nghiệm thu: `python -m pytest tests/recalls tests/accounts -q` (TC08: khách vào `/admin/` bị chuyển tới đăng nhập, khách vẫn vào được `/` và `/lookup/`; sửa hồ sơ làm tăng `version`).

### [ ] T3.06 · Read service và adapter DB kèm version — Tây · Hạn 10/12 12:00
- Phụ thuộc: T3.04, T3.05.
- Việc: trong `app/recalls/repository.py` thêm `list_records(filters, page)` (lọc theo tên, mã lô, nguồn), `get_record(id)`, `get_dataset_state()`; `load_recall_dataset()` trả `version` dạng `<snapshot_label>#<DatasetState.version>`; cache kết quả theo `DatasetState.version` và vô hiệu khi version đổi.
- Nghiệm thu: test cho thấy sửa một hồ sơ trong Admin thì lần gọi `load_recall_dataset()` kế tiếp trả `version` mới và dữ liệu mới; `python -m pytest tests/recalls -q` pass.

### [ ] T2.07 · Nối `decide()` với DB thật — Kim · Hạn 10/12 12:00
- Phụ thuộc: T3.06. Đọc trước: `app/recalls/repository.py`.
- Việc: chạy engine với `RECALLLENS_DATASET=db`. Hồi quy: cùng bộ truy vấn fixture cho kết quả giống nhau giữa dataset CSV và dataset DB. Test: dòng thuộc nhóm review → `UNCERTAIN`, không bao giờ `MATCHED`; hồ sơ có điều kiện → yêu cầu xác minh; DB rỗng → `EngineError(DATASET_EMPTY)`; thiếu artifacts → `EngineError(ARTIFACTS_MISSING)`; `version` đổi → matcher dựng lại.
- Nghiệm thu: `python -m pytest tests/modeling -q` pass (có TC02–TC04 và TC06 trên dữ liệu DB).

### [ ] T4.04 · Trang kết quả hoàn chỉnh — Tiên · Hạn 10/12 12:00
- Phụ thuộc: T4.03. Đọc trước: AGENTS.md mục 2 (quy tắc 1, 2, 5).
- Việc:
  1. `app/scanner/messages.py`: ánh xạ status và reason sang tiếng Việt. Nhãn: MATCHED → "Khớp hồ sơ thu hồi"; NOT_MATCHED → "Chưa thấy trong dữ liệu đã thu thập"; UNCERTAIN → "Cần xác minh". Không dùng chữ "an toàn" cho NOT_MATCHED.
  2. Hiển thị: lý do, bảng evidence (số văn bản, URL dạng link, locator, phạm vi, điều kiện), ứng viên gần đúng, trường cần kiểm tra, thông điệp bắt buộc với ngày hoặc phiên bản dữ liệu thật.
  3. UNCERTAIN: nút "Xác minh lại" (về trang review) và "Nhập tay". Lỗi kỹ thuật: trang lỗi riêng, không có nhãn nào trong ba trạng thái.
  4. Cờ xác nhận lấy từ thao tác người dùng, không đặt True trong code.
- Nghiệm thu: `python -m pytest tests/scanner -q` (với mock: cả ba trạng thái và trang lỗi hiển thị đúng; thông điệp bắt buộc có mặt; không có chuỗi "an toàn" ngoài thông điệp đó).

### [ ] T1.05 · 20–30 ảnh thật và nhãn tay — Hội · Hạn 10/12 12:00
- Phụ thuộc: không. Đọc trước: `data/eval/mini_e2e/README.md`.
- Việc: chụp 20–30 ảnh bao bì thật (ít nhất 5 ảnh có số lô phun mực hoặc dập nổi, ít nhất 3 ảnh mờ hoặc lệch), không có người hay thông tin cá nhân; đặt vào `data/eval/mini_e2e/images/` (đã gitignore); điền `data/eval/mini_e2e/labels.csv` từ mẫu `labels_template.csv` (quy tắc gán nhãn trong README cùng thư mục; mã lô là chuỗi); viết `data/eval/mini_e2e/validate_labels.py` kiểm đủ cột, giá trị `quality` ∈ clear|blur|tilt và `print_type` ∈ printed|inkjet|embossed, mã lô đọc `dtype=str`, trùng tên ảnh, tệp ảnh có tồn tại, và đếm số ảnh theo `quality` và `print_type`.
- Nghiệm thu: `python data/eval/mini_e2e/validate_labels.py` thoát mã 0, in số ảnh theo `quality` và `print_type`, và xác nhận có ≥ 5 ảnh inkjet hoặc embossed, ≥ 3 ảnh blur hoặc tilt, tổng 20–30 ảnh.

### [ ] T1.06 · Research: EDA và đánh giá M0–M2 — Hội · Hạn 10/12 16:00
- Phụ thuộc: T1.04, T2.04. Đọc trước: `artifacts/README.md`.
- Việc: `/research/eda/` (EDA kho thu hồi, EDA ảnh và nhãn) và `/research/evaluation/` (bảng M0–M2: TP, FP, TN, FN, AP, AN, Precision, Recall, F1, FPR, FNR, Coverage; chú thích E2 và E4). Chỉ đọc artifacts có sẵn, không tính lại trong request. Thiếu số OCR hoặc end-to-end thì hiển thị "chưa có số liệu", không tạo số.
- Nghiệm thu: `python -m pytest tests/research -q` (TC10: số trên trang khớp tệp metrics; thiếu tệp thì trang vẫn 200 và báo thiếu); mở PR trước 17:00.

### [ ] T4.05 · Trang chủ, tra cứu thủ công, danh mục — Tiên · Hạn 10/12 16:00
- Phụ thuộc: T3.06, T4.03. Đọc trước: `app/recalls/repository.py`.
- Việc:
  1. Trang chủ: hướng dẫn ba bước, phạm vi snapshot (ngày và số dòng lấy từ dataset thật), nguồn.
  2. `/lookup/`: nhập tên và mã lô, tạo query với `input_source="MANUAL"`, ba ô xác nhận do người dùng chọn, gọi `decide` cùng quy tắc M2, dùng chung trang kết quả.
  3. `/catalog/` (tìm và lọc theo tên, mã lô, nguồn) và `/catalog/<id>/` qua read service của Tây.
- Nghiệm thu: `python -m pytest tests/scanner -q` (TC05: nhập tay và sửa trường không chạy lại OCR); mở PR trước 17:00.

### [ ] T3.07 · Cổng 2: review chéo và merge — Tây · Hạn 10/12 18:00
- Phụ thuộc: mọi PR 10/12 mở trước 17:00. Đọc trước: AGENTS.md mục 7.
- Việc: review chéo (TV3 và TV1); merge `main` theo thứ tự skeleton → DB và engine → scanner và research; chạy `RECALLLENS_ENGINE=real RECALLLENS_DATASET=db` với snapshot thật đã import; chạy checklist dưới; tag `gate2-ok`.
- Nghiệm thu (Cổng 2):
  - [ ] Điện thoại → OCR → xác nhận → DB thật → kết quả
  - [ ] Admin đăng nhập, import chạy, khách bị chặn khỏi admin
  - [ ] `/research/` hiển thị đúng
  - [ ] `python -m pytest -q` pass trên `main`
  - [ ] `docs/KNOWN_ISSUES.md` đã cập nhật

### [ ] T2.08 · Chạy mini-test lần 1 — Kim · Hạn 10/12 20:00
- Phụ thuộc: T1.05, T2.07. Đọc trước: `data/eval/mini_e2e/README.md`.
- Việc: viết `src/evaluation/e2e_mini.py`: đọc `labels.csv` và ảnh, chạy `extract_images` rồi `decide`, ghi `artifacts/metrics/e2e_mini_v1/results.jsonl` và `summary.json`. Tóm tắt gồm: tỷ lệ trích đúng tên, số lô, ngày (so khớp chuỗi chính xác, ghi rõ n; so khớp có chuẩn hóa chỉ để báo thêm, không tự sửa dữ liệu); phân bố ba trạng thái ở kịch bản "người dùng chấp nhận nguyên OCR" (`confirmations` đặt True, ghi rõ đây là mô phỏng) và kịch bản không xác nhận; thời gian lần đầu và các lần sau (median, p95, n; với n nhỏ p95 xấp xỉ giá trị lớn nhất); danh sách ca lỗi. Không ghi đè artifacts DSC.
- Nghiệm thu: `python src/evaluation/e2e_mini.py --labels data/eval/mini_e2e/labels.csv` tạo `summary.json` có `n`, tỷ lệ theo trường, phân bố trạng thái, thời gian; thoát mã 0; `python -m pytest tests/evaluation -q` pass.

### [ ] T1.07 · SYSTEM_DESIGN.md và khung báo cáo — Hội · Hạn 10/12 21:00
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
| T2.02 + T3.01 | 09/12 07:40 | Đọc chữ ký bằng `inspect.signature`, trích mã state/reason từ `matching.py`, đọc header và đếm dòng `data/processed/*.csv` | `docs/APP_INTEGRATION.md` v0.1: 18 dòng bảng xác minh, 0 ô `?`; 3 trạng thái, 19 mã lý do, 62 cột; `record_id` duy nhất, không trùng giữa ba tệp. Còn chờ: Tây xác nhận mục 5, commit. Không sửa `src/` | 0f93bc0 (chưa commit) |

## Blocker đang mở

| Task | Chờ ai | Cần gì | Ghi lúc |
| --- | --- | --- | --- |
| T2.02 + T3.01 | Tây (TV3) | Xác nhận bằng văn bản mục 5 `docs/APP_INTEGRATION.md` (định dạng `load_recall_dataset()`, 62 cột, DB phải giữ các cột `*_key`, `*_norm`), rồi tích ô xác nhận ở đầu tài liệu | 09/12 07:40 |
| T2.02 + T3.01 | Cả nhóm | Thống nhất 2 thay đổi so với code cũ: `decide` lấy cờ xác nhận chỉ từ `confirmations`; chốt chặn dòng review không ra `MATCHED` | 09/12 07:40 |
