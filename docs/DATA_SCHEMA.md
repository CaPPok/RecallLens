# DATA_SCHEMA.md — Dữ liệu thu hồi trong DB (T3.03–T3.06)

Chủ tài liệu: Tây (TV3). Lập 09/12/2026 từ header và dữ liệu thật của `data/processed/recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv` (snapshot 06/12/2026, đọc `dtype=str`, `keep_default_na=False`, `utf-8-sig`). Hợp đồng liên quan: `docs/APP_INTEGRATION.md` v0.2 mục 5, 5.1, 8.3.

## 1. Ba tệp nguồn

| Tệp | Nhóm (`source_group`) | Số dòng | `recall_scope` | Ghi chú |
| --- | --- | --- | --- | --- |
| `recall_batch_clean.csv` | `clean` | 227 | 227 `SPECIFIC_BATCH` | Mọi dòng có mã lô; 170 mã lô bắt đầu bằng `0` |
| `recall_batch_review.csv` | `review` | 11 | 11 `SPECIFIC_BATCH` | Chỉ để yêu cầu xác minh; 7 mã lô bắt đầu bằng `0` |
| `recall_supplement.csv` | `supplement` | 48 | 47 `ALL_BATCHES`, 1 `CONDITIONAL` | `batch_number` rỗng ở cả 48 dòng, hợp lệ |

- Ba tệp cùng header 62 cột, cùng thứ tự (danh sách trong `app/recalls/columns.py`, trùng hợp đồng mục 5.2).
- **Định danh nguồn ổn định: `record_id`.** Duy nhất trong từng tệp và giữa ba tệp (286 giá trị). Tiền tố thật: `VN-B…` và `VN-V…` (clean, review), `VN-S…` (supplement). Đây là khóa upsert; không tạo khóa từ tên + mã lô.
- `recall_id` định danh văn bản thu hồi (13 giá trị). Các cột `document_number`, `issuing_authority`, `notice_date`, `recall_type`, `source_url` nhất quán trong cùng `recall_id` trên cả ba tệp.
- `retrieved_at` của mọi dòng là `2026-12-06`; import dùng giá trị lớn nhất làm `DatasetState.snapshot_label`.
- `barcode` rỗng ở mọi dòng của snapshot.

## 2. Cột CSV

Mọi cột là chuỗi. Ví dụ lấy từ dữ liệu công khai của snapshot (không có dữ liệu cá nhân). "Matcher" = cột `RecallMatcher` đọc (hợp đồng mục 1). "Dẫn xuất" = cột do `src/preprocessing/recall_preprocessing.py` tạo (R1).

### 2.1 Cột nguồn (39)

| Cột | Ý nghĩa | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| `record_id` | Định danh dòng nguồn | `VN-B001` | Unique, khóa upsert, matcher |
| `recall_id` | Định danh văn bản thu hồi | `VN-2026-NAN` | Khóa của `RecallNotice` |
| `product_name` | Tên sản phẩm như văn bản ghi | `Nestlé NAN INFINIPRO A2 1 400g` | Bắt buộc |
| `product_category` | Nhóm sản phẩm | `Sữa công thức` | |
| `brand` | Nhãn hiệu | `NAN` | Phần lớn rỗng |
| `package_size` | Quy cách | `400g` | |
| `batch_number` | Mã lô nguyên văn | `51240017A1`, `0725` | Chuỗi, giữ số 0 đầu (R2) |
| `manufacture_date` | NSX dạng ISO | `2025-02-12` | Rỗng nếu nguồn không ghi |
| `expiry_date` | HSD dạng ISO | `2027-04-24` | |
| `date_label` | Nhãn hạn trên văn bản | `HSD`, `HD` | |
| `manufacturer` | Nhà sản xuất | `Công ty Cổ phần Dược BMP` | |
| `responsible_company` | Doanh nghiệp chịu trách nhiệm | `Công ty TNHH Nestlé Việt Nam` | |
| `declaration_number` | Số tự công bố/đăng ký | `2375/2019/ĐKSP` | |
| `declaration_date_raw` | Ngày công bố, nguyên văn | `12/3/2019` | Không chuẩn hóa |
| `barcode` | Mã vạch | (rỗng) | |
| `recall_scope` | Phạm vi thu hồi | `SPECIFIC_BATCH`, `ALL_BATCHES`, `CONDITIONAL` | Matcher |
| `market` | Thị trường | `VN` | |
| `geographic_scope` | Phạm vi địa lý | `Việt Nam; phạm vi theo văn bản thu hồi` | Evidence |
| `notice_date` | Ngày văn bản, ISO | `2026-03-17` | |
| `notice_month` | Tháng văn bản | `2026-03` | |
| `document_number` | Số văn bản | `1357/ATTP-SP` | Evidence; có thể rỗng |
| `issuing_authority` | Cơ quan ban hành | `Cục An toàn thực phẩm` | |
| `recall_type` | Loại thu hồi | `AUTHORITY_DIRECTED`, `VOLUNTARY_PRECAUTIONARY` | |
| `recall_reason` | Lý do thu hồi | `Hàng giả theo kết luận cơ quan chức năng` | Evidence |
| `recall_start_date`, `recall_end_date` | Thời hạn thu hồi công bố | `2026-01-08` | Phần lớn rỗng |
| `status_as_of_snapshot` | Trạng thái tại ngày snapshot | `UNKNOWN_CURRENT_STATUS` | Evidence |
| `source_url` | Đường dẫn văn bản gốc | `https://vfa.gov.vn/...pdf` | Bắt buộc, Evidence |
| `secondary_source_url` | Nguồn phụ | `https://www.nestle.com.vn/...` | |
| `source_locator` | Vị trí trong văn bản | `Mục 2; bảng Nestlé STT 1` | Evidence |
| `verification_note` | Ghi chú kiểm chứng | `Mã lô và HSD từ bảng doanh nghiệp...` | |
| `matching_eligible` | Nguồn đủ điều kiện đối sánh | `true`, `false` | |
| `retrieved_at` | Ngày thu thập | `2026-12-06` | Nhãn snapshot |
| `source_file`, `source_row` | Tệp và dòng trong văn bản gốc | `1` | |
| `source_description_raw` | Mô tả nguyên văn | `Thực phẩm bảo vệ sức khỏe ...` | |
| `manufacture_date_raw`, `expiry_date_raw` | Ngày nguyên văn | `4/8/2025` | Không chuẩn hóa lại |
| `quality_flag` | Cờ chất lượng | `OK`, `PRODUCT_SCOPE_ONLY` | |

### 2.2 Cột dẫn xuất (23)

| Cột | Cách tính (logic có sẵn trong repo) | Matcher |
| --- | --- | --- |
| `source_table` | `batch` hoặc `supplement` | |
| `product_key` | `name_key(product_name)` | bắt buộc |
| `batch_key` | `batch_key(batch_number)`: trim + NFC, giữ số 0 đầu và hoa/thường | bắt buộc |
| `batch_candidate_key` | `batch_key.upper()`, chỉ để tìm ứng viên | |
| `manufacturer_key` | `name_key(manufacturer)` | có |
| `package_key` | `name_key(package_size)` | có |
| `manufacture_date_norm`, `expiry_date_norm`, `notice_date_norm` | `iso_date(...)` của cột tương ứng | NSX, HSD |
| `*_date_state` | `AVAILABLE`, `MISSING` hoặc `INVALID` | |
| `notice_month_norm` | `YYYY-MM` từ `notice_date_norm` hoặc `notice_month` | |
| `batch_length`, `batch_pattern`, `leading_zero` | Đặc trưng mã lô (EDA) | |
| `date_order_issue`, `mfg_after_notice` | Kiểm thứ tự ngày | |
| `source_eligible`, `duplicate_candidate`, `same_product_batch_multiple_rows` | Cờ tiền xử lý, dạng `True`/`False` | |
| `preprocessing_review_reason`, `matching_eligible_clean` | Lý do đưa sang review; `True` khi vào clean | |

`name_key`, `batch_key`, `iso_date` ở `src/utils/data_utils.py`; công thức đầy đủ ở `prepare_table()` trong `src/preprocessing/recall_preprocessing.py`. App không tự viết normalization.

## 3. Model (`app/recalls/models.py`)

| Model | Khóa | Nội dung |
| --- | --- | --- |
| `RecallRecord` | `record_id` (unique) | Đủ 62 cột CSV, cùng tên, kiểu `CharField`/`TextField`, `default=""`, không `null` (R2, R3). Thêm: `source_group` (clean/review/supplement), `review_status`, `is_active`, `version` (đếm số lần dòng đổi), `product` (FK), `notice` (FK), `created_at`, `updated_at`. |
| `Product` | unique (`product_key`, `manufacturer_key`, `package_key`) | Định danh sản phẩm để gom và tra cứu (244 sản phẩm trong snapshot). Chỉ để hiển thị; matcher đọc cột trên `RecallRecord`. |
| `RecallNotice` | `recall_id` (unique) | Số văn bản, cơ quan, ngày, loại, `source_url`. |
| `ImportRun` | id | Một lần import thật: thời điểm, thư mục, `status` (success/failed), `counts`, `errors`, `version_before`, `version_after`, `backup_path`. Dry-run không ghi. |
| `DatasetState` | một dòng, pk=1 | `snapshot_label`, `version` (số nguyên, R6), `updated_at`. Chỉ đổi qua `DatasetState.bump()`, bắt buộc trong `transaction.atomic()`. |

`review_status`: `not_required` (clean, supplement khi import), `needs_review` (mọi dòng review khi import), `approved`, `rejected` (do Admin, T3.05).

Lưu cột trùng giữa `RecallRecord` và `Product`/`RecallNotice` là chủ ý: `load_recall_dataset()` đọc thẳng 62 cột của `RecallRecord`, nên dict trả ra luôn bằng đúng CSV; `Product`, `RecallNotice` cập nhật cùng transaction khi import.

## 4. Validation import (`app/recalls/importer.py`)

### 4.1 Lỗi nghiêm trọng: từ chối cả lần import

Không ghi gì, `DatasetState.version` không đổi, ghi một `ImportRun` `failed`.

- Thiếu một trong ba tệp; không đọc được tệp (IO, mã hóa, CSV hỏng).
- Header không đúng 62 cột hợp đồng (thiếu hoặc thừa cột).
- Lỗi DB trong transaction (vi phạm ràng buộc, lỗi ghi). Lỗi khi sao lưu (`--backup`).

### 4.2 Lỗi mềm: bỏ dòng, ghi vào `ImportRun.errors`

Mỗi dòng nhận tối đa một mã, xét theo thứ tự:

| Mã (cột trong báo cáo) | Điều kiện |
| --- | --- |
| `duplicate` (trùng) | `record_id` lặp, trong một tệp hoặc giữa các tệp. Các bản giống hệt (cùng nhóm, cùng nội dung): giữ dòng đầu, các dòng sau tính `duplicate`. Nội dung khác nhau: mọi dòng của `record_id` đó tính `duplicate`, không nhập dòng nào |
| `identity_error` (định danh) | Thiếu `record_id`, `recall_id` hoặc `product_name` |
| `scope_error` (phạm vi) | `recall_scope` ngoài `SPECIFIC_BATCH`/`ALL_BATCHES`/`CONDITIONAL`; dòng clean không phải `SPECIFIC_BATCH`; dòng supplement là `SPECIFIC_BATCH` |
| `source_error` (nguồn) | `source_url` rỗng hoặc không bắt đầu bằng `http://`/`https://` |
| `batch_error` (mã lô) | Dòng **clean** `SPECIFIC_BATCH` có `batch_number` rỗng. Dòng review và dòng `ALL_BATCHES`/`CONDITIONAL` thiếu mã lô vẫn hợp lệ (hợp đồng 5.1) |
| `date_error` (ngày) | `manufacture_date`, `expiry_date` hoặc `notice_date` khác rỗng nhưng không phải ngày ISO `YYYY-MM-DD` hợp lệ |
| `derived_error` (dẫn xuất) | `product_key`, `batch_key`, `batch_candidate_key`, `manufacturer_key`, `package_key`, `*_date_norm` khác giá trị tính lại bằng logic repo (R1). Tệp kiểm thử phải tính lại các cột này khi đổi cột gốc |

Dry-run in theo từng tệp: số dòng đọc, hợp lệ và số dòng theo từng mã lỗi; `đọc = hợp lệ + tổng lỗi`. `--json` in cùng số liệu ở khóa `files.<tệp>` (`read`, `valid`, `duplicate`, `identity_error`, `scope_error`, `source_error`, `batch_error`, `date_error`, `derived_error`), dùng cho `data/test_fixtures/import/expected.json` (T1.03).

### 4.3 Ghi DB (import thật)

- Một `transaction.atomic()`; upsert theo `record_id`.
- Dòng mới: nhóm theo tệp; review → `needs_review`, clean/supplement → `not_required`; `is_active=True`.
- Dòng đã có, 62 cột khác: cập nhật, `RecallRecord.version += 1`; giữ `is_active`, `review_status` do Admin đặt (import không kích hoạt lại dòng đã vô hiệu hóa).
- Dòng đã có ở nhóm khác: **không đổi nhóm**, không ghi, báo `group_conflict` (Admin xử lý). Vì vậy import không bao giờ đưa dòng review vào clean.
- `DatasetState.version` tăng đúng 1 trong cùng transaction khi có ít nhất một dòng tạo mới hoặc cập nhật; import lại dữ liệu y hệt không tăng.
- Dòng có trong DB nhưng không có trong CSV: giữ nguyên (không xóa).
- `--backup`: sao lưu DB bằng SQLite online backup vào `RECALLLENS_BACKUP_DIR` (mặc định `backups/`, đã gitignore) và kiểm `integrity_check` trước khi ghi.

## 5. Read service và `load_recall_dataset()` (`app/recalls/repository.py`)

- `load_recall_dataset()` trả `{"clean", "review", "supplement", "version"}`; mỗi dict đúng 62 khóa theo thứ tự CSV, giá trị `str`, không có ID Django.
- `clean`, `supplement`: chỉ `is_active=True`. `review`: mọi dòng nhóm review trừ `rejected` (kể cả dòng đã vô hiệu hóa, vì dòng review chỉ dẫn tới `UNCERTAIN`).
- `version` = `<snapshot_label>#<DatasetState.version>`, ví dụ `2026-12-06#1`. DB chưa import: ba danh sách rỗng và `empty#0` (engine ném `DATASET_EMPTY`).
- Đọc version và dữ liệu trong cùng một transaction; cache trong tiến trình theo `(snapshot_label, DatasetState.version)` và tự vô hiệu ngay khi version đổi (T3.06). Cache chỉ được ghi sau khi transaction ngoài cùng commit; dữ liệu của transaction bị rollback không bao giờ vào cache.
- Read service cho UI (`T4.05`): `list_records(filters, page, page_size)` (lọc `product_name`, `batch_number`, `source`, `q`, `source_group`, `recall_scope`), `get_record(record_id_or_pk)`, `get_dataset_state()`. Cả ba dùng cùng điều kiện hiển thị R5 với `load_recall_dataset()`, nên danh mục, trang chi tiết và số đếm luôn khớp đúng các dòng engine nhận.

## 6. Django Admin, phân quyền và duyệt review đưa vào clean (T3.05)

- Cập nhật 11/12/2026 (ADM-16..ADM-22, hướng dẫn vận hành ở `docs/ADMIN_GUIDE.md`):
  - Ba nhóm quyền được tạo và đặt lại sau mỗi `migrate` (`GROUP_CODENAMES` ở `app/recalls/apps.py`): `DataEditor` (xem, thêm, sửa), `DataReviewer` (xem, `recalls.approve_recallrecord`), `DataAdmin` (cả hai, cộng `recalls.import_via_web`). Không nhóm nào có quyền xóa: xóa cứng chỉ superuser (ADM-17).
  - Bảng mới `AuditEntry` (migration `0003`): người thao tác, thời gian, hành động, lý do, giá trị trước/sau của các trường đã đổi, phiên bản dữ liệu sau thao tác. Chỉ đọc trong Admin.
  - Sửa `Product`/`RecallNotice` đồng bộ các trường đã đổi xuống mọi `RecallRecord` liên kết, tính lại cột dẫn xuất, tăng version (ADM-16). Sửa một `RecallRecord` không còn ghi đè `Product`/`RecallNotice` dùng chung.
  - Duyệt review → clean cần `approve_recallrecord` (không cần `change`) và người duyệt khác người đã tạo/sửa hồ sơ (ADM-21).
  - Form Admin không tạo hoặc chuyển hồ sơ vào `clean` và không đặt `review_status='approved'`; form mang `expected_version` để chặn ghi đè khi hai người cùng sửa (kiểm toán 11/12, `tests/recalls/AUDIT_TV3_2026-12-11.md`).
  - Chính sách version: mọi thay đổi ở bất kỳ cột nào trong 62 cột hoặc ở `source_group`/`review_status`/`is_active` đều tăng version, vì engine nhận đủ 62 cột.
- `ImportRun` và `DatasetState` luôn chỉ đọc trong Admin. Không có mật khẩu mặc định trong repo (`python app/manage.py createsuperuser`).
- Mọi thao tác thêm/sửa/xóa `RecallRecord` làm thay đổi dữ liệu đối sánh đều: (a) tính lại cột dẫn xuất bằng logic chuẩn hóa của repo (`src/utils/data_utils.py`, R1); (b) tăng `DatasetState.version` trong cùng `transaction.atomic()` (R6). Lưu lỗi hoặc không thay đổi dữ liệu thì không tăng version.
- Action Admin trên `RecallRecord`:
  - **Vô hiệu hóa** (`is_active=False`) và **Kích hoạt** (`is_active=True`, bỏ qua dòng nhóm `review` hoặc `review_status` là `needs_review`/`rejected` để không kích hoạt dòng mơ hồ).
  - **Duyệt đưa vào clean**: chỉ hiển thị và cho phép người có quyền `recalls.approve_recallrecord` + `change_recallrecord`. Không thể đổi trực tiếp `source_group` từ `review` sang `clean` trên form sửa.
- Danh sách kiểm tra nghiệp vụ bắt buộc khi duyệt `review` → `clean` (`validate_for_clean_approval` ở `app/recalls/services.py`):
  1. Dòng đang ở nhóm `review` và `review_status != 'rejected'`.
  2. Đủ định danh: `record_id`, `recall_id`, `product_name` không rỗng.
  3. `recall_scope == 'SPECIFIC_BATCH'` và `batch_number` không rỗng (nhóm clean chỉ nhận `SPECIFIC_BATCH` có mã lô).
  4. `source_url` là URL `http://` hoặc `https://` hợp lệ (có host).
  5. Các ngày khác rỗng (`manufacture_date`, `expiry_date`, `notice_date`) đúng chuẩn ISO `YYYY-MM-DD`, và `manufacture_date <= expiry_date` nếu cả hai có mặt.
  6. Đạt đủ điều kiện: đặt `source_group='clean'`, `review_status='approved'`, `is_active=True`, tính lại cột dẫn xuất theo R1, đồng bộ `Product`/`RecallNotice`, ghi `LogEntry`, và tăng `DatasetState.version` trong cùng transaction. Không đạt: từ chối và báo rõ lý do, không tăng version.
