# APP_INTEGRATION.md — Hợp đồng engine ↔ app

**Phiên bản v0.1** · 09/12/2026 · Chủ tài liệu: Kim (TV2) · Xác nhận: Kim (TV2) ☐, Tây (TV3) ☐ (đánh dấu khi đã xác nhận bằng văn bản trong nhóm)

Tài liệu này chốt chữ ký ba hàm app dùng: `extract_images`, `decide` (engine, TV2) và `load_recall_dataset` (dữ liệu, TV3). Mọi chi tiết dưới đây đã đối chiếu với code thật ở git `0f93bc0`. Không tìm thấy bản nháp trước đó trong repo hay trên nhánh nào, nên v0.1 viết thẳng từ code và từ mô tả task trong `PLAN.md` (T2.05, T3.04).

App chỉ gọi engine qua `app/scanner/engine_client.py` (AGENTS.md mục 6). `src/` không import Django.

## 1. Xác minh với code thật

| Mục | Đề xuất (PLAN.md) | Code thật | Kết luận cho v0.1 |
| --- | --- | --- | --- |
| Hàm phân tích hiện có | `analyze_images` | `src/modeling/pipeline.py`: `analyze_images(engine, matcher, images, variant='original', corrections=None, scope_verified=False)` → `{ocr_lines, fields, query, decision}` | Giữ nguyên hành vi (T2.05 có test hồi quy). App không gọi trực tiếp. |
| Kiểu của `images` | danh sách ảnh | `list[PIL.Image.Image]`. `recognize_image` → `variants()` gọi `ImageOps.exif_transpose(image).convert('RGB')`, nên ảnh phải là đối tượng PIL; không nhận path hay bytes | `extract_images` nhận `list[PIL.Image.Image]`. App tự mở file bằng Pillow (kiểm loại và nội dung ảnh ở Form). |
| Biến thể ảnh | `variant="original"` | `src/preprocessing/image_preprocessing.py`: `original`, `gray_resize`, `clahe`, `adaptive_threshold` | Mặc định `original`; giá trị khác chỉ để thử nghiệm. |
| Engine OCR | singleton | `src/modeling/ocr.py`: `RapidEngine(device='cpu')`, chỉ CPU; tạo mới mỗi lần mất ~1,7–2 s (`docs/ENV.md`) | `app_api` tạo lười một lần, dùng lại cho mọi request. |
| Hàm tạo `RecallMatcher` | nhận dataset | `src/modeling/matching.py`: `RecallMatcher(clean, review, supplement)`, mỗi đối số là iterable các `dict` theo tên cột CSV; `RecallMatcher.from_root(root)` đọc `data/processed/*.csv` | `decide` dựng matcher từ `dataset["clean"|"review"|"supplement"]`, cache theo `dataset["version"]`. |
| `RecallMatcher.match` | M2 | `match(query, method='M2')`, `method` ∈ `M0`, `M1`, `M2` | App luôn dùng `M2`. |
| Cột matcher đọc trên mỗi bản ghi | tên cột CSV | Bắt buộc: `record_id`, `product_key`, `batch_key`, `recall_scope`. Đọc khi có: `manufacturer_key`, `package_key`, `responsible_company`, `manufacture_date_norm`, `expiry_date_norm`. Evidence trả về 16 cột (mục 4.3) | `load_recall_dataset()` phải trả đủ các cột này, kể cả các cột dẫn xuất `*_key`, `*_norm` (mục 5). |
| Trích xuất trường | `extract_images` → `fields` | `src/modeling/extraction.py`: `extract(lines)` → dict 6 trường; `to_query(fields, corrections=None, scope_verified=False)` → query | `extract_images` = OCR mọi ảnh + `extract`. `decide` = `to_query` + ghi đè cờ từ `confirmations` + `match`. |
| Cờ xác nhận | `confirmations` do người dùng chọn | `to_query` đặt `identity_verified=True` khi có `corrections["product_name"]`, `batch_verified=True` khi có `corrections["batch_number"]`; `scope_verified` là tham số riêng | **Khác đề xuất.** `decide` lấy ba cờ CHỈ từ `confirmations` (quy tắc 5), không suy ra từ việc người dùng sửa trường. `analyze_images` cũ không đổi. |
| Mã trạng thái | ba trạng thái | `MATCHED`, `NOT_MATCHED`, `UNCERTAIN` (mỗi nhánh của `match`) | Khớp. |
| Mã lý do | — | 19 mã, liệt kê ở mục 4.4 (trích tự động từ `matching.py`) | Danh sách chốt cho `app/scanner/messages.py`. |
| Trạng thái trường | — | `AVAILABLE`, `AMBIGUOUS`, `MISSING`, `REVIEW_UNPARSED`, `SUGGESTED`, `INVALID_DATE`, `REFERENCE_ONLY`, `RELATIVE_DURATION` | Mục 3.2. |
| Lỗi kỹ thuật | `EngineError(code, message)` | Chưa có. Code hiện ném `RuntimeError` (thiếu gói OCR), `ValueError` (ảnh sai kiểu, sai `method`) | T2.05 thêm `EngineError`; mã ở mục 6. |
| Quy tắc 6 (review, có điều kiện) | không bao giờ `MATCHED` | Bản ghi `CONDITIONAL` → `UNCERTAIN CONDITIONAL_SCOPE_REVIEW` ✔. Bản ghi review khớp chính xác → `UNCERTAIN SOURCE_REVIEW_REQUIRED` ✔. **Lỗ hổng:** nhánh phạm vi toàn sản phẩm lấy bản ghi từ cả ba nhóm, nên một dòng review có `recall_scope=ALL_BATCHES` có thể ra `MATCHED ALL_BATCHES_SCOPE_VERIFIED`. Snapshot hiện tại: 11/11 dòng review là `SPECIFIC_BATCH` nên chưa xảy ra | `decide` thêm chốt chặn: nếu kết quả `MATCHED` mà evidence có `record_id` thuộc nhóm review thì trả `UNCERTAIN SOURCE_REVIEW_REQUIRED`. Có test ở T2.05. |
| Ngày snapshot trong kết quả | ngày hoặc phiên bản dữ liệu thật | `matching.SNAPSHOT = '2026-12-06'` cố định trong code | `decide` thêm khóa `dataset_version` lấy từ `dataset["version"]`; UI hiển thị cả hai. |
| Định dạng `load_recall_dataset()` | dict nhóm + `version` | `RecallMatcher.from_root` đọc CSV bằng `read_csv` (`dtype=str`, `keep_default_na=False`, `utf-8-sig`) rồi `.to_dict('records')` | Mục 5. TV3 xác nhận. |

## 2. Tổng quan luồng

```
ảnh (PIL) ──extract_images──► {ocr_lines, fields} ──(người dùng sửa, xác nhận)──►
decide(fields, corrections, confirmations, dataset) ──► decision {status, reason, evidence, ...}
                                                ▲
                       load_recall_dataset() ───┘  (csv: src/modeling/csv_dataset.py · db: app/recalls/repository.py)
```

Module: `src/modeling/app_api.py` (thật, T2.05) và `src/modeling/app_api_mock.py` (mock, T2.03) có cùng chữ ký.

## 3. `extract_images`

```python
def extract_images(images: list[PIL.Image.Image], variant: str = "original") -> dict
```

- Đầu vào: 1–4 ảnh (`RECALLLENS_MAX_IMAGES`), mỗi ảnh ≤ 10 MB (`RECALLLENS_MAX_IMAGE_MB`). Engine kiểm lại, không chỉ dựa vào UI.
- Đầu ra: `{"ocr_lines": [...], "fields": {...}}`.
- Lỗi: `EngineError("INVALID_IMAGE" | "OCR_FAILED", ...)`. Không bao giờ trả decision.

### 3.1 `ocr_lines`

Danh sách, mỗi phần tử: `{"text": str, "confidence": float, "polygon": [[x, y] × 4], "image_index": int}`.

### 3.2 `fields`

Sáu khóa: `product_name`, `batch_number`, `manufacture_date`, `expiry_date`, `package_size`, `manufacturer`. Mỗi trường:

```json
{"value": "0725", "state": "AVAILABLE", "raw": ["0725"],
 "candidates": [{"value": "0725", "confidence": 0.97, "line_index": 3}], "source": "OCR"}
```

- `value` là `str`, rỗng nếu `state` khác `AVAILABLE`. Mã lô luôn là chuỗi, giữ số 0 đầu.
- Ngày đã chuẩn hóa dạng `YYYY-MM-DD`.
- `product_name` có thêm `suggestions`: tối đa 5 dòng OCR gợi ý, chỉ là gợi ý, người dùng phải xác nhận.

| `state` | Nghĩa |
| --- | --- |
| `AVAILABLE` | Đúng một giá trị hợp lệ |
| `AMBIGUOUS` | Nhiều giá trị hợp lệ khác nhau, hoặc trạng thái lẫn lộn |
| `MISSING` | Không thấy nhãn trường |
| `SUGGESTED` | Chỉ `product_name`: không có nhãn, có gợi ý |
| `REVIEW_UNPARSED` | Thấy nhãn nhưng giá trị không đọc được |
| `INVALID_DATE` | Ngày không tồn tại, hoặc NSX sau HSD |
| `REFERENCE_ONLY` | Ngày dạng "xem trên bao bì" |
| `RELATIVE_DURATION` | Hạn dạng "12 tháng kể từ NSX" |

## 4. `decide`

```python
def decide(fields: dict, corrections: dict | None, confirmations: dict, dataset: dict) -> dict
```

### 4.1 Đầu vào

- `fields`: lấy nguyên từ `extract_images`, hoặc dựng tay cho tra cứu thủ công (T4.05).
- `corrections`: `{tên trường: str}`, chỉ gồm trường người dùng đã sửa. Giá trị sửa không được tính là của OCR.
- `confirmations`: `{"identity_verified": bool, "batch_verified": bool, "scope_verified": bool}`. Chỉ True khi người dùng tích ô sau khi xem văn bản OCR (quy tắc 5); thiếu khóa coi là False.
- `dataset`: kết quả `load_recall_dataset()` (mục 5).
- Tùy chọn `input_source`: `"OCR"` (mặc định) hoặc `"MANUAL"` cho `/lookup/`.

### 4.2 Query gửi `match`

`decide` dựng query bằng `to_query(fields, corrections, scope_verified)`, rồi ghi đè `identity_verified`, `batch_verified`, `scope_verified` bằng giá trị trong `confirmations`, và đặt `input_source`. Các khóa của query: `input_source`, `market` (`"VN"`), `product_name`, `batch_number`, `manufacture_date`, `expiry_date`, `package_size`, `manufacturer`, `suggested_product_names`, `product_state`, `batch_state`, ba cờ xác nhận.

### 4.3 Decision

```json
{"method": "M2", "status": "UNCERTAIN", "reason": "VERIFY_OCR_IDENTITY_AND_BATCH",
 "snapshot": "2026-12-06", "dataset_version": "csv-2026-12-06",
 "evidence": [{...}], "candidates": [{...}], "disclaimer": "..."}
```

- `evidence`: danh sách bản ghi, mỗi bản ghi 16 khóa: `record_id`, `recall_id`, `product_name`, `batch_number`, `manufacturer`, `responsible_company`, `package_size`, `manufacture_date_norm`, `expiry_date_norm`, `recall_scope`, `geographic_scope`, `document_number`, `source_url`, `source_locator`, `status_as_of_snapshot`, `recall_reason`.
- `candidates`: tối đa 10 bản ghi gần đúng, có 16 khóa trên cộng `name_similarity` (float) và `batch_edit_distance` (int hoặc null). Ứng viên không bao giờ là bằng chứng khớp.
- `dataset_version`: khóa mới do `decide` thêm (code hiện chưa có).
- `disclaimer`: chuỗi tiếng Việt của engine, dạng phủ định. UI dùng thông điệp bắt buộc trong `app/scanner/messages.py`, không hiển thị chuỗi này thay cho thông điệp đó.

### 4.4 Mã trạng thái và lý do (M2)

| `status` | `reason` | Khi nào |
| --- | --- | --- |
| `MATCHED` | `EXACT_IDENTITY_BATCH_SCOPE` | Tên và mã lô khớp chính xác một bản ghi clean, không xung đột thuộc tính, đã xác nhận phạm vi (và tên, lô nếu nguồn là OCR) |
| `MATCHED` | `ALL_BATCHES_SCOPE_VERIFIED` | Đúng một bản ghi thu hồi toàn sản phẩm, đã xác nhận tên và phạm vi |
| `NOT_MATCHED` | `VERIFIED_LOT_ABSENT_FROM_SNAPSHOT` | Tên có trong snapshot, mã lô đã xác nhận nhưng không có trong snapshot |
| `NOT_MATCHED` | `NO_EXACT_RECORD_IN_SNAPSHOT` | Không có bản ghi chính xác, không có ứng viên gần |
| `UNCERTAIN` | `MISSING_OR_UNVERIFIED_PRODUCT` | Chưa có tên sản phẩm |
| `UNCERTAIN` | `AMBIGUOUS_INPUT` | Trường tên hoặc lô ở trạng thái không chắc chắn |
| `UNCERTAIN` | `MARKET_NOT_VERIFIED` | Thị trường khác VN |
| `UNCERTAIN` | `CONDITIONAL_SCOPE_REVIEW` | Có bản ghi thu hồi có điều kiện |
| `UNCERTAIN` | `VERIFY_PRODUCT_AND_LOCAL_SCOPE` | Có bản ghi toàn sản phẩm, chưa xác nhận tên hoặc phạm vi |
| `UNCERTAIN` | `MULTIPLE_SCOPE_RECORDS` | Nhiều bản ghi toàn sản phẩm cùng tên |
| `UNCERTAIN` | `MISSING_BATCH` | Thiếu mã lô |
| `UNCERTAIN` | `SOURCE_REVIEW_REQUIRED` | Khớp bản ghi nhóm review |
| `UNCERTAIN` | `ATTRIBUTE_CONFLICT` | Khớp tên và lô nhưng NSX, HSD, nhà sản xuất hoặc quy cách mâu thuẫn |
| `UNCERTAIN` | `MULTIPLE_EXACT_RECORDS` | Nhiều bản ghi khớp chính xác |
| `UNCERTAIN` | `VERIFY_NOTICE_SCOPE` | Khớp chính xác, chưa xác nhận phạm vi |
| `UNCERTAIN` | `VERIFY_OCR_IDENTITY_AND_BATCH` | Khớp chính xác từ OCR, chưa xác nhận tên và lô |
| `UNCERTAIN` | `NEAR_CANDIDATES_VERIFY` | Không khớp chính xác nhưng có ứng viên gần |
| `UNCERTAIN` | `VERIFY_OCR_FIELDS` | Nguồn OCR, chưa xác nhận tên và lô, không có ứng viên |

Mã thứ 19, `NAME_ONLY_BASELINE`, chỉ có ở M0 (dùng cho đánh giá); app không gặp mã này.

## 5. `load_recall_dataset` (T3.01 · TV3)

```python
def load_recall_dataset() -> dict   # {"clean": [...], "review": [...], "supplement": [...], "version": str}
```

- Mỗi nhóm là `list[dict]`, mỗi dict có đúng **62 khóa** là tên cột của `data/processed/recall_batch_*.csv` (ba tệp cùng header). Mọi giá trị là `str` (rỗng thay cho null), giống `read_csv(dtype=str, keep_default_na=False)`. Mã lô giữ số 0 đầu (snapshot có 170/227 mã lô clean và 7/11 mã lô review bắt đầu bằng `0`).
- Cột matcher bắt buộc phải có giá trị đúng như CSV: `record_id`, `product_key`, `batch_key`, `recall_scope`; nên có thêm `manufacturer_key`, `package_key`, `responsible_company`, `manufacture_date_norm`, `expiry_date_norm` và 16 cột evidence. Các cột `*_key`, `*_norm` là cột dẫn xuất do tiền xử lý tạo ra. DB phải lưu chúng, hoặc tính lại bằng đúng `src.utils.data_utils.name_key` / `batch_key`. Không tự viết lại quy tắc chuẩn hóa.
- `record_id` là định danh nguồn ổn định: duy nhất trong từng tệp và không trùng giữa ba tệp (`VN-B…` cho clean và review, `VN-S…` cho supplement).
- `recall_scope` trong snapshot: clean và review chỉ có `SPECIFIC_BATCH`; supplement có `ALL_BATCHES` (47 dòng) và `CONDITIONAL` (1 dòng). `batch_key` của supplement luôn rỗng.
- `version`:
  - `csv-<snapshot>` cho adapter CSV (`csv-2026-12-06`), theo T2.05;
  - `<snapshot_label>#<DatasetState.version>` cho DB, theo T3.06.
  - Engine chỉ so sánh bằng chuỗi, không phân tích cấu trúc.
- Lọc theo T3.04: `clean` và `supplement` chỉ lấy `is_active=True`; `review` lấy mọi dòng trừ `rejected`.
- Số dòng snapshot 06/12/2026: clean 227, review 11, supplement 48.

Danh sách 62 cột, theo thứ tự trong CSV:

`record_id`, `recall_id`, `product_name`, `product_category`, `brand`, `package_size`, `batch_number`, `manufacture_date`, `expiry_date`, `date_label`, `manufacturer`, `responsible_company`, `declaration_number`, `declaration_date_raw`, `barcode`, `recall_scope`, `market`, `geographic_scope`, `notice_date`, `notice_month`, `document_number`, `issuing_authority`, `recall_type`, `recall_reason`, `recall_start_date`, `recall_end_date`, `status_as_of_snapshot`, `source_url`, `secondary_source_url`, `source_locator`, `verification_note`, `matching_eligible`, `retrieved_at`, `source_file`, `source_row`, `source_description_raw`, `manufacture_date_raw`, `expiry_date_raw`, `quality_flag`, `source_table`, `product_key`, `batch_key`, `batch_candidate_key`, `manufacturer_key`, `package_key`, `manufacture_date_norm`, `manufacture_date_state`, `expiry_date_norm`, `expiry_date_state`, `notice_date_norm`, `notice_date_state`, `notice_month_norm`, `batch_length`, `batch_pattern`, `leading_zero`, `date_order_issue`, `mfg_after_notice`, `source_eligible`, `duplicate_candidate`, `same_product_batch_multiple_rows`, `preprocessing_review_reason`, `matching_eligible_clean`

Cách lưu từng cột trong DB (model nào, có giữ cột cờ tiền xử lý không) do T3.03 quyết và ghi ở `docs/DATA_SCHEMA.md`. Hợp đồng chỉ yêu cầu dict trả ra có đủ 62 khóa trên.

## 6. `EngineError`

`EngineError(code: str, message: str)`, ở `src/modeling/app_api.py` (T2.05). App bắt lỗi này và hiển thị trang lỗi riêng, không bao giờ hiển thị thành một trong ba trạng thái.

| `code` | Khi nào |
| --- | --- |
| `INVALID_IMAGE` | Ảnh không mở được, sai kiểu, quá 10 MB, hoặc quá 4 ảnh |
| `OCR_FAILED` | Engine OCR không khởi tạo được hoặc lỗi khi chạy |
| `DATASET_EMPTY` | Cả ba nhóm rỗng |
| `ARTIFACTS_MISSING` | Thiếu model hoặc tệp engine cần |

## 7. Mock và fixtures

Chưa có. T2.03 tạo `src/modeling/app_api_mock.py` (cùng chữ ký mục 3–4, mọi decision có `"mock": true`) và `tests/fixtures/engine/*.json`; khi đó cập nhật mục này.

## 8. Lịch sử

| Phiên bản | Ngày | Thay đổi |
| --- | --- | --- |
| v0.1 | 09/12/2026 | Bản đầu, viết từ code tại `0f93bc0` (T2.02 + T3.01). Chờ Tây xác nhận mục 5. |
