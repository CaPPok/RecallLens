# APP_INTEGRATION.md — Hợp đồng engine ↔ app

**Phiên bản v0.8** · 11/12/2026 · Chủ tài liệu: Kim (TV2)

- Căn cứ: văn bản nhóm "Xác nhận hợp đồng tích hợp DSC – SSIIC" (09/12/2026), thống nhất R1–R6, hai thay đổi wrapper và các yêu cầu bổ sung (mục 9).
- Xác nhận cá nhân: Kim (TV2) ☑ (09/12/2026) · Tây (TV3) ☑ (09/12/2026, Tây đã xác nhận; Kim ghi vào tài liệu). Mỗi người tự tích sau khi đọc bản v0.2. Không merge module phụ thuộc hợp đồng trước khi cả hai ô được tích.
- v0.3 (T2.03) chỉ bổ sung: chỗ đặt `EngineError` (mục 6) và mock, fixtures (mục 7). Chữ ký, mã trạng thái, mã lý do và R1–R6 không đổi so với v0.2.
- v0.4 (11/12/2026, Kim quyết theo yêu cầu demo, báo nhóm): đổi **hành vi**, không đổi chữ ký, mã trạng thái hay mã lý do. (1) Mục 3.2: trường số lô, NSX, HSD không có nhãn nhận gợi ý từ dòng không nhãn. (2) Mục 4.6: chốt chặn số lô (KI-07). App không phải sửa để chạy; đề xuất hiển thị cho TV4 ở `docs/KNOWN_ISSUES.md` KI-12.
- v0.6 (11/12/2026, Kim, theo yêu cầu demo; Kim sửa cả phần `app/scanner` liên quan theo yêu cầu, đã báo Tiên; gộp trên v0.5 `AppMatcher` của Hội và T4.07 dd/mm/yyyy của Tiên): thêm hàm `parse_date` (mục 3.3) và khóa `batch_references` của decision (mục 4.7); ngày NSX/HSD trong `fields` đọc thêm dạng có dấu cách, viết liền (mục 3.2). Không đổi mã trạng thái, mã lý do.
- v0.7 (11/12/2026, Kim): đổi **hành vi** so mã lô theo ô xác nhận lô (mục 4.6, KI-14). Tick `batch_verified` → so khớp chính xác (bỏ qua hoa/thường), lô lệch không còn là ứng viên; không tick → lô lệch một thao tác hoặc trông giống (O/0, I/L/1, S/5, B/8, Z/2, G/6, dấu phân cách) là ứng viên, kết quả `UNCERTAIN`. Tên gần khớp (KI-15): thêm luật so tên gần (thiếu/thêm từ, bỏ dấu) cho ứng viên, và hồ sơ không có lô (toàn sản phẩm, có điều kiện) được lấy làm ứng viên theo tên dù người dùng có nhập lô. Không đổi chữ ký, mã trạng thái, mã lý do, fixtures. Test TV4 cần sửa: hai test scanner gửi `O725` có tick ô lô nhưng kỳ vọng ứng viên gần giống.
- v0.8 (11/12/2026, Tây làm theo quyết định của người dùng, chờ Kim và Tiên review): **đổi hợp đồng** (mục 4.8). (1) Xác nhận tên + mã lô là một hành động "Xác nhận thông tin và đối chiếu", gắn với giá trị đã xem; không còn cờ phạm vi chung. (2) Phạm vi trả lời sau khi đã hiện đúng một hồ sơ: `confirmations["scope"] = {record_id, dataset_version, answer}`, `answer` ∈ `APPLIES`, `NOT_APPLICABLE`, `UNKNOWN`. (3) Hai mã lý do mới `SCOPE_NOT_APPLICABLE`, `SCOPE_UNDETERMINED` (UNCERTAIN). (4) Bỏ luật v0.7 "tick lô → so chính xác": lô gần của cùng sản phẩm luôn là ứng viên và cho `UNCERTAIN` kể cả khi đã xác nhận. Chữ ký hàm không đổi. Có 4 fixture mới; fixture `decision_matched.json` sinh bằng hai bước.

Tài liệu này chốt chữ ký ba hàm app dùng: `extract_images`, `decide` (engine, TV2) và `load_recall_dataset` (dữ liệu, TV3). Mọi chi tiết về code hiện có đã đối chiếu với code thật ở git `0f93bc0` (`src/` không đổi từ `0c73210`). Những điểm ghi "v0.2" là hành vi mới của wrapper, chưa có trong code (làm ở T2.03, T2.05).

## 0. Kiến trúc

- Django + SQLite, Modular Monolith: một tiến trình Django.
- Không tách FE, BE và AI Service thành các server riêng; không có REST API riêng.
- Pipeline nghiên cứu DSC trong `src/` giữ nguyên. Lớp tích hợp SSIIC gồm `src/modeling/app_api.py`, `app_api_mock.py` và `csv_dataset.py`.
- App chỉ gọi engine qua `app/scanner/engine_client.py` (AGENTS.md mục 6). `src/` không import Django.

## 1. Xác minh với code thật

| Mục | Đề xuất (PLAN.md) | Code thật | Kết luận |
| --- | --- | --- | --- |
| Hàm phân tích hiện có | `analyze_images` | `src/modeling/pipeline.py`: `analyze_images(engine, matcher, images, variant='original', corrections=None, scope_verified=False)` → `{ocr_lines, fields, query, decision}` | Giữ nguyên hành vi (T2.05 có test hồi quy). App không gọi trực tiếp. |
| Kiểu của `images` | danh sách ảnh | `list[PIL.Image.Image]`. `recognize_image` → `variants()` gọi `ImageOps.exif_transpose(image).convert('RGB')`, nên ảnh phải là đối tượng PIL; không nhận path hay bytes | `extract_images` nhận `list[PIL.Image.Image]`. App tự mở file bằng Pillow (kiểm loại và nội dung ở Form). |
| Biến thể ảnh | `variant="original"` | `src/preprocessing/image_preprocessing.py`: `original`, `gray_resize`, `clahe`, `adaptive_threshold` | Mặc định `original`; giá trị khác chỉ để thử nghiệm. |
| Engine OCR | singleton | `src/modeling/ocr.py`: `RapidEngine(device='cpu')`, chỉ CPU; tạo mới ~1,7–2 s (`docs/ENV.md`) | `app_api` tạo lười một lần, dùng lại cho mọi request. |
| Hàm tạo `RecallMatcher` | nhận dataset | `src/modeling/matching.py`: `RecallMatcher(clean, review, supplement)`, mỗi đối số là iterable các `dict` theo tên cột CSV; `RecallMatcher.from_root(root)` đọc `data/processed/*.csv` | `decide` dựng matcher từ `dataset["clean"|"review"|"supplement"]`, cache theo `dataset["version"]`. |
| `RecallMatcher.match` | M2 | `match(query, method='M2')`, `method` ∈ `M0`, `M1`, `M2` | App luôn dùng `M2`. |
| Cột matcher đọc trên mỗi bản ghi | tên cột CSV | Bắt buộc: `record_id`, `product_key`, `batch_key`, `recall_scope`. Đọc khi có: `manufacturer_key`, `package_key`, `responsible_company`, `manufacture_date_norm`, `expiry_date_norm`. Evidence trả về 16 cột (mục 4.3) | `load_recall_dataset()` trả đủ 62 khóa, kể cả cột dẫn xuất `*_key`, `*_norm` (mục 5, R1). |
| Trích xuất trường | `extract_images` → `fields` | `src/modeling/extraction.py`: `extract(lines)` → dict 6 trường; `to_query(fields, corrections=None, scope_verified=False)` → query | `extract_images` = OCR mọi ảnh + `extract`. `decide` = `to_query` + ghi đè cờ từ `confirmations` + `match` + chốt chặn review. |
| Cờ xác nhận | `confirmations` do người dùng chọn | `to_query` đặt `identity_verified=True` khi có `corrections["product_name"]`, `batch_verified=True` khi có `corrections["batch_number"]`; `scope_verified` là tham số riêng | **Đã thống nhất (v0.2):** `decide` lấy ba cờ CHỈ từ `confirmations`, không suy ra từ `corrections`. `analyze_images` cũ không đổi. |
| Nguồn nhập | OCR hoặc nhập tay | `to_query` luôn đặt `input_source='OCR'`; `match` bỏ qua hai bước "xác nhận OCR" khi nguồn khác `OCR` | **v0.2:** `decide(..., *, input_source="OCR")`, keyword-only, nhận `"OCR"` hoặc `"MANUAL"`. Mock và engine thật cùng chữ ký. |
| Mã trạng thái | ba trạng thái | `MATCHED`, `NOT_MATCHED`, `UNCERTAIN` | Khớp. |
| Mã lý do | — | 19 mã (mục 4.4, trích tự động từ `matching.py`) | Danh sách chốt cho `app/scanner/messages.py`. |
| Trạng thái trường | — | `AVAILABLE`, `AMBIGUOUS`, `MISSING`, `REVIEW_UNPARSED`, `SUGGESTED`, `INVALID_DATE`, `REFERENCE_ONLY`, `RELATIVE_DURATION` | Mục 3.2. |
| Lỗi kỹ thuật | `EngineError(code, message)` | Chưa có. Code hiện ném `RuntimeError` (thiếu gói OCR), `ValueError` (ảnh sai kiểu, sai `method`) | **v0.3 (T2.03):** `EngineError` với 6 mã (mục 6), có thêm `DATASET_INVALID` và `DATASET_LOAD_FAILED`, đặt ở `src/modeling/app_contract.py`. |
| Quy tắc 6 (review, có điều kiện) | không bao giờ `MATCHED` | `CONDITIONAL` → `UNCERTAIN CONDITIONAL_SCOPE_REVIEW` ✔. Review khớp chính xác → `UNCERTAIN SOURCE_REVIEW_REQUIRED` ✔. **Lỗi gốc:** nhánh phạm vi toàn sản phẩm lấy bản ghi từ cả ba nhóm, nên dòng review có `recall_scope=ALL_BATCHES` có thể ra `MATCHED ALL_BATCHES_SCOPE_VERIFIED`. Snapshot hiện tại: 11/11 dòng review là `SPECIFIC_BATCH`, nên chưa xảy ra | **Đã thống nhất (v0.2):** chốt chặn trong `decide` (mục 4.5), test review `ALL_BATCHES`. Lỗi gốc ghi ở `docs/KNOWN_ISSUES.md`; `matching.py` không sửa. |
| Ngày snapshot trong kết quả | ngày hoặc phiên bản dữ liệu thật | `matching.SNAPSHOT = '2026-12-06'` cố định | `decide` thêm khóa `dataset_version` từ `dataset["version"]`; UI hiển thị cả hai. |
| Định dạng `load_recall_dataset()` | dict nhóm + `version` | `RecallMatcher.from_root` đọc CSV bằng `read_csv` (`dtype=str`, `keep_default_na=False`, `utf-8-sig`) rồi `.to_dict('records')` | Mục 5 (R1–R6 đã thống nhất). |

## 2. Tổng quan luồng

```
ảnh (PIL) ──extract_images──► {ocr_lines, fields} ──(người dùng sửa, xác nhận)──►
decide(fields, corrections, confirmations, dataset, *, input_source) ──► decision
                                     ▲
           load_recall_dataset() ────┘  (csv: src/modeling/csv_dataset.py · db: app/recalls/repository.py)
```

Module: `src/modeling/app_api.py` (thật, T2.05) và `src/modeling/app_api_mock.py` (mock, T2.03, đã có) có cùng chữ ký, kể cả tham số keyword-only. Hằng số hợp đồng, `EngineError`, `validate_dataset` và `apply_review_guard` nằm chung ở `src/modeling/app_contract.py` (đã có) để hai engine dùng chung.

## 3. `extract_images`

```python
def extract_images(images: list[PIL.Image.Image], variant: str = "original") -> dict
```

- Đầu vào: 1–4 ảnh (`RECALLLENS_MAX_IMAGES`), mỗi ảnh ≤ 10 MB (`RECALLLENS_MAX_IMAGE_MB`). Engine kiểm lại, không chỉ dựa vào UI.
- Đầu ra: `{"ocr_lines": [...], "fields": {...}}`.
- Lỗi: `EngineError("INVALID_IMAGE" | "OCR_FAILED" | "ARTIFACTS_MISSING", ...)`. Không bao giờ trả decision.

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
- Ghi chú hành vi (T2.06, 10/12/2026). `extract_images` dùng `extraction.extract_app`; `extract` của DSC giữ nguyên. Chữ ký, mã trạng thái, mã lý do không đổi.
  - Nhãn tiếng Việt khớp cả khi OCR mất hoặc đổi dấu ("Só lô", "So lo", "Ngay san xuat"; các chữ phải cách nhau). Giá trị giữ nguyên, không đổi ký tự nào. `ocr_lines` trả về vẫn là văn bản OCR gốc.
  - Nhãn số lô, NSX, HSD đứng một mình trên dòng (giá trị ở dòng kế, như chữ in dọc) ra `REVIEW_UNPARSED`, `value` rỗng. Nếu dòng kế đọc được thì giá trị đó chỉ vào `candidates`, không tự điền: thứ tự dòng OCR không bảo đảm nên có thể là giá trị của nhãn khác. Trước T2.06 ca này ra `MISSING`.
  - `suggestions` bỏ dòng có ít hơn 3 chữ cái, hoặc nhiều chữ số hơn chữ cái (ngày, giờ, ký hiệu như `27 10 26 B2 16:30`, `"SG"`).
- Ghi chú hành vi v0.4 (11/12/2026, `extraction.add_unlabeled_candidates`). Trường số lô, NSX, HSD **không có nhãn ở đâu cả** (trước đây `MISSING`) nhận gợi ý từ các dòng không chứa nhãn nào; trường ra `REVIEW_UNPARSED`, `value` rỗng, ứng viên có thêm khóa `"basis": "UNLABELED"`. Không tự điền, người dùng phải chọn và tick. Đây là luật theo mẫu, không phải mô hình học máy, và không tra kho dữ liệu.
  - Ngày: mọi chuỗi ngày đầy đủ mà `classify_date` nhận (ví dụ `19.06.2025`, `13/08/25`); gợi ý cho cả NSX (cũ trước) và HSD (mới trước), bỏ ngày đã là gợi ý của trường kia. Chuỗi liền `270725` không được gợi ý.
  - Số lô: chuỗi 6–20 chữ và số, có ít nhất 1 chữ cái và 3 chữ số (ví dụ `51700017C2`); bỏ chuỗi kết thúc bằng đơn vị (`800g`) và mã chuẩn (`ISO22000`). Mã lô chỉ có chữ số không được gợi ý khi không có nhãn (không phân biệt được với ngày, mã vạch, số điện thoại). Giữ nguyên ký tự, không đổi O/0, I/1.
  - Tối đa 5 gợi ý mỗi trường. Trường đã có nhãn (kể cả `REVIEW_UNPARSED` do nhãn đứng riêng dòng) không bị đổi.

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

- Ghi chú hành vi v0.6. Trên đường app, ngày ở dòng kề nhãn, dòng không nhãn và giá trị sau nhãn mà `classify_date` không đọc được (ví dụ `HSD 221120`, `NSX 02 04 26`) được đọc bằng `parse_date` (mục 3.3); chỉ ngày đầy đủ được đưa vào `candidates` (khóa `basis`: `UNLABELED` hoặc `LABEL_REPARSED`), trường vẫn `REVIEW_UNPARSED`, không tự điền. Giá trị `AVAILABLE` vẫn theo `classify_date` như trước.

### 3.3 `parse_date` (v0.6)

```python
def parse_date(value: str) -> dict   # {"value": str, "precision": "day" | "month" | "year" | ""}
```

Có ở cả `app_api` và `app_api_mock`; app gọi qua `engine_client.parse_date` (dùng khi người dùng chạm một dòng OCR để điền NSX/HSD). Cài đặt: `src/modeling/dates.py`.

- Thứ tự ngày-tháng-năm; ngày, tháng 1–2 chữ số; năm 2 chữ số (hiểu là 20yy) hoặc 4 chữ số (1990–2099). Dấu phân cách `/`, `.`, `-`, dấu cách (được trộn, ví dụ `09 06.2027`) hoặc viết liền 6/8 chữ số (`020426`, `02042026`). Cũng nhận `YYYY-MM-DD`.
- `"day"` → `YYYY-MM-DD`, chỉ khi là ngày có thật (`31/02/2026` → rỗng). `"month"` → `YYYY-MM` (dạng `06/2027`). `"year"` → `YYYY` khi chuỗi (sau nhãn) chỉ là năm.
- Chỉ `"day"` được điền vào NSX/HSD: ô ngày của form và dữ liệu thu hồi dùng ngày đầy đủ, và M2 coi ngày không đầy đủ là xung đột thuộc tính.
- Không đổi hay đoán ký tự nào; chuỗi 6 chữ số luôn đọc là ngày-tháng-năm (quy ước in tại Việt Nam), nên một mã số bất kỳ có thể bị đọc thành ngày: kết quả chỉ là gợi ý để người dùng chọn.

## 4. `decide`

```python
def decide(fields: dict, corrections: dict | None, confirmations: dict, dataset: dict,
           *, input_source: str = "OCR") -> dict
```

### 4.1 Đầu vào

- `fields`: lấy nguyên từ `extract_images`, hoặc dựng tay cho tra cứu thủ công (T4.05).
- `corrections`: `{tên trường: str}`, chỉ gồm trường người dùng đã sửa. Giá trị sửa không được tính là của OCR và **không làm bật cờ xác nhận nào**.
- `confirmations`: `{"identity_verified": bool, "batch_verified": bool, "scope": {...} | None}` (v0.8, mục 4.8). Hai cờ chỉ True khi người dùng bấm xác nhận sau khi xem văn bản OCR (quy tắc 5); thiếu khóa, hoặc giá trị không phải `True` kiểu bool, đều coi là False. `scope_verified` không còn tác dụng trên app: `app_query` luôn đặt False, phạm vi chỉ đến từ `scope` gắn hồ sơ và phiên bản dữ liệu.
- `dataset`: kết quả `load_recall_dataset()` (mục 5). Sai định dạng thì ném `EngineError("DATASET_INVALID")`; cả ba nhóm rỗng thì ném `EngineError("DATASET_EMPTY")`.
- `input_source` (keyword-only): `"OCR"` (mặc định, luồng quét ảnh) hoặc `"MANUAL"` (`/lookup/`). Giá trị khác là lỗi lập trình: ném `ValueError` và test phải bắt được, không đưa thành decision.

### 4.2 Query gửi `match`

`decide` làm theo thứ tự:
1. Dựng query bằng `to_query(fields, corrections, False)`.
2. Ghi đè `identity_verified`, `batch_verified` bằng giá trị trong `confirmations`; `scope_verified` = False (v0.8).
3. Đặt `scope_answer` = `bound_scope_answer(confirmations, dataset["version"])`: `{record_id, answer}` hoặc None nếu thiếu, sai dạng hay khác phiên bản dữ liệu (v0.8).
4. Đặt `input_source`.

Các khóa của query: `input_source`, `market` (`"VN"`), `product_name`, `batch_number`, `manufacture_date`, `expiry_date`, `package_size`, `manufacturer`, `suggested_product_names`, `product_state`, `batch_state`, ba cờ xác nhận.

### 4.3 Decision

```json
{"method": "M2", "status": "UNCERTAIN", "reason": "VERIFY_OCR_IDENTITY_AND_BATCH",
 "snapshot": "2026-12-06", "dataset_version": "csv-2026-12-06", "input_source": "OCR",
 "evidence": [{...}], "candidates": [{...}], "batch_references": [{...}], "disclaimer": "..."}
```

- `evidence`: danh sách bản ghi, mỗi bản ghi 16 khóa: `record_id`, `recall_id`, `product_name`, `batch_number`, `manufacturer`, `responsible_company`, `package_size`, `manufacture_date_norm`, `expiry_date_norm`, `recall_scope`, `geographic_scope`, `document_number`, `source_url`, `source_locator`, `status_as_of_snapshot`, `recall_reason`.
- `candidates`: tối đa 10 bản ghi gần đúng, có 16 khóa trên cộng `name_similarity` (float) và `batch_edit_distance` (int hoặc null). Ứng viên không bao giờ là bằng chứng khớp.
- `dataset_version`, `input_source`: khóa mới do `decide` thêm.
- `batch_references` (v0.6, mục 4.7): hồ sơ có cùng số lô, chỉ để tham khảo.
- `disclaimer`: chuỗi của engine, dạng phủ định. UI dùng thông điệp bắt buộc trong `app/scanner/messages.py`, không dùng chuỗi này thay thế.

### 4.4 Mã trạng thái và lý do (M2)

| `status` | `reason` | Khi nào |
| --- | --- | --- |
| `MATCHED` | `EXACT_IDENTITY_BATCH_SCOPE` | Tên và mã lô khớp chính xác một bản ghi clean, không xung đột thuộc tính, đã xác nhận phạm vi (và tên, lô nếu nguồn là OCR) |
| `MATCHED` | `ALL_BATCHES_SCOPE_VERIFIED` | Đúng một bản ghi thu hồi toàn sản phẩm (không thuộc review, xem mục 4.5), đã xác nhận tên và phạm vi |
| `NOT_MATCHED` | `VERIFIED_LOT_ABSENT_FROM_SNAPSHOT` | Tên có trong snapshot, tên và mã lô đã xác nhận, mã lô không có trong snapshot và **không còn ứng viên của cùng sản phẩm hoặc tên gần** (v0.8). Không cần câu trả lời phạm vi |
| `NOT_MATCHED` | `NO_EXACT_RECORD_IN_SNAPSHOT` | Không có bản ghi chính xác, không có ứng viên gần |
| `UNCERTAIN` | `MISSING_OR_UNVERIFIED_PRODUCT` | Chưa có tên sản phẩm |
| `UNCERTAIN` | `AMBIGUOUS_INPUT` | Trường tên hoặc lô ở trạng thái không chắc chắn |
| `UNCERTAIN` | `MARKET_NOT_VERIFIED` | Thị trường khác VN |
| `UNCERTAIN` | `CONDITIONAL_SCOPE_REVIEW` | Có bản ghi thu hồi có điều kiện |
| `UNCERTAIN` | `VERIFY_PRODUCT_AND_LOCAL_SCOPE` | Có bản ghi toàn sản phẩm, chưa xác nhận tên hoặc phạm vi |
| `UNCERTAIN` | `MULTIPLE_SCOPE_RECORDS` | Nhiều bản ghi toàn sản phẩm cùng tên |
| `UNCERTAIN` | `MISSING_BATCH` | Thiếu mã lô |
| `UNCERTAIN` | `SOURCE_REVIEW_REQUIRED` | Khớp bản ghi nhóm review, kể cả khi chốt chặn mục 4.5 hạ cấp từ `MATCHED` |
| `UNCERTAIN` | `ATTRIBUTE_CONFLICT` | Khớp tên và lô nhưng NSX, HSD, nhà sản xuất hoặc quy cách mâu thuẫn |
| `UNCERTAIN` | `MULTIPLE_EXACT_RECORDS` | Nhiều bản ghi khớp chính xác |
| `UNCERTAIN` | `VERIFY_NOTICE_SCOPE` | Khớp chính xác đúng một hồ sơ (lô cụ thể hoặc toàn sản phẩm), chưa có câu trả lời phạm vi cho hồ sơ đó (v0.8: `evidence` có đúng một hồ sơ để hỏi) |
| `UNCERTAIN` | `SCOPE_NOT_APPLICABLE` | v0.8: người dùng trả lời "Không phù hợp" cho phạm vi của hồ sơ đang hiện. Không bao giờ thành `NOT_MATCHED` |
| `UNCERTAIN` | `SCOPE_UNDETERMINED` | v0.8: người dùng trả lời "Chưa xác định" |
| `UNCERTAIN` | `VERIFY_OCR_IDENTITY_AND_BATCH` | Khớp chính xác từ OCR, chưa xác nhận tên và lô |
| `UNCERTAIN` | `NEAR_CANDIDATES_VERIFY` | Không khớp chính xác nhưng có ứng viên gần; từ v0.4 cả khi tên lạ nhưng mã lô trùng chính xác lô của hồ sơ (mục 4.6) |
| `UNCERTAIN` | `VERIFY_OCR_FIELDS` | Nguồn OCR, chưa xác nhận tên và lô, không có ứng viên |

Mã `NAME_ONLY_BASELINE` chỉ có ở M0 (dùng cho đánh giá); app không gặp mã này. Từ v0.8 có 20 mã lý do.

### 4.5 Chốt chặn hồ sơ review (v0.2)

Sau `match`, nếu `status == "MATCHED"` và `evidence` có ít nhất một `record_id` thuộc `dataset["review"]`, thì `decide` trả `UNCERTAIN` với reason `SOURCE_REVIEW_REQUIRED`. Kết quả giữ nguyên `evidence` và `candidates` để người dùng xem nguồn.

Hồ sơ review không bao giờ là căn cứ cho `MATCHED`, bất kể `recall_scope`. Test bắt buộc: một dòng review có `recall_scope=ALL_BATCHES`, đủ ba cờ xác nhận → `UNCERTAIN SOURCE_REVIEW_REQUIRED`.

### 4.6 Ứng viên, thuộc tính và phạm vi trên app (v0.5, KI-07)

`app_api.decide` và mock dùng `matching_app.AppMatcher`; mã trả về vẫn là `method="M2"`. CLI nghiên cứu, pipeline DSC và M2 oracle vẫn dùng `matching.RecallMatcher`. Chữ ký, ba trạng thái, các reason code, khóa evidence/candidates và schema DB giữ nguyên.

- Ứng viên gồm các hồ sơ theo luật tên cũ (tên chính xác hoặc similarity ≥ 0,85, lô gần tối đa một thao tác khi có lô) và hồ sơ SPECIFIC_BATCH có cùng mã lô, kể cả thiếu tên. Nếu đã có tên gần, các hồ sơ tìm được theo lô vẫn tham gia xếp hạng. Danh sách duy nhất theo record_id, tối đa 10. Thứ tự ưu tiên lần lượt là tên đúng, mã đúng cả hoa thường, không có thuộc tính mâu thuẫn, số thuộc tính trùng, độ giống tên, khoảng cách lô và record_id. Khi thiếu tên, gợi ý OCR chỉ giúp xếp hạng. Hồ sơ nhiều hơn 10 có thể bị cắt.
- Khóa lô chính xác giữ nguyên số 0 đầu, chữ hoa thường và dấu phân cách. Để tương thích v0.4, khác biệt chỉ về hoa thường vẫn có thể tạo ứng viên. `batch_edit_distance` tính trên chuỗi viết hoa để tìm ứng viên. Giá trị 0 của trường này không đủ chứng minh lô chính xác. Không tự thay O/0 hoặc I/1. Ứng viên không tự xác lập danh tính.
- **So mã lô theo ô xác nhận lô (v0.7, KI-14) — đã thay bằng mục 4.8 ở v0.8.** Ứng viên theo lô nay luôn dùng luật "không tick" bên dưới, dù lô đã xác nhận hay chưa.
  - *Tick `batch_verified`* (người dùng đã đối chiếu từng ký tự): mã lô so khớp chính xác, chỉ bỏ qua hoa/thường. Ứng viên theo lô chỉ gồm hồ sơ cùng mã (`batch_edit_distance` = 0). Ví dụ `O725` có tick, đủ ba cờ → `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT`, hồ sơ `0725` không nằm trong candidates. Khác biệt chỉ về hoa/thường với lô của cùng sản phẩm (`51240017a1`) không bao giờ thành `NOT_MATCHED`: ra `UNCERTAIN NEAR_CANDIDATES_VERIFY`.
  - *Không tick*: mã lô so lệch. Ứng viên gồm hồ sơ có lô lệch tối đa một thao tác, hoặc có cùng "hình dạng" sau khi viết hoa, bỏ dấu phân cách `. / _ -` và khoảng trắng, gộp ký tự dễ nhầm O/0, I/L/1, S/5, B/8, Z/2, G/6 (`matching_app.lot_shape`; ví dụ `5124-0017A1`, `5124OO17A1` với `51240017A1`). Kết quả `UNCERTAIN NEAR_CANDIDATES_VERIFY`. Hình dạng chỉ dùng để gợi ý ứng viên, không bao giờ xác nhận khớp hay sửa mã người dùng nhập.
  - Chỉ đổi `matching_app.AppMatcher`; `matching.RecallMatcher` (DSC, M2 oracle) giữ nguyên. Ô tên (`identity_verified`) không áp dụng quy tắc này (Kim chốt 11/12): tên trên bao bì thường khác tên trong văn bản thu hồi (KI-07), nên tên luôn so gần khớp để tạo ứng viên.
- **Tên gần khớp (v0.7, KI-15).** Chỉ tạo ứng viên (`UNCERTAIN`), không bao giờ là evidence; bằng chứng vẫn cần `product_key` trùng chính xác. Một tên gõ "gần" tên hồ sơ khi thỏa một trong ba điều (`AppMatcher._name_near`):
  1. similarity ≥ 0,85 trên tên như gõ (luật cũ);
  2. similarity ≥ 0,85 sau khi bỏ dấu tiếng Việt cả hai bên;
  3. so theo từ, bỏ dấu, bỏ **từ chung** (từ có trong hơn 5% số tên khác nhau của kho; snapshot 06/12/2026: `thực, phẩm, bổ, sung, samjin, plus`): chung ít nhất 2 từ, và hoặc mọi từ gõ đều có trong tên hồ sơ (gõ thiếu từ), hoặc mọi từ của hồ sơ đều được gõ và thừa tối đa 1 từ (gõ thêm từ). Thay một từ bằng từ khác (`NUTRIQUEEN KIDS` với `NUTRIQUEEN DIABETES`) là sản phẩm khác dòng, không gần.
  - Hồ sơ không có mã lô (`ALL_BATCHES`, `CONDITIONAL`) áp dụng cho mọi lô, nên được lấy làm ứng viên chỉ theo tên, kể cả khi người dùng có nhập lô (trước v0.7 bị loại, tên gõ thiếu một từ kèm lô ra `NOT_MATCHED` 47/47 hồ sơ toàn sản phẩm). Hồ sơ có lô vẫn cần lô gần theo ô xác nhận lô (mục trên).
  - Giới hạn: gõ vừa thiếu từ vừa thêm từ (`Sữa hạt QA Gold 400g`) không gần theo luật 3; tên chỉ gồm từ chung (`Thực phẩm bổ sung`) không tạo ứng viên.
- Đối với lô cụ thể, so ngày sau khi chuẩn hóa toàn bộ giá trị ISO hoặc DD/MM/YYYY hợp lệ. Ô trống trong nguồn không xung đột với ngày hợp lệ đã cung cấp. Ngày nhập vô hiệu, tương đối hoặc NSX sau HSD dẫn tới ATTRIBUTE_CONFLICT trên đường xét lô. Fields và corrections gốc vẫn nguyên vẹn. Với VN-B001, HSD 24/04/2027 và 2027-04-24 có cùng kết quả. Khi thiếu xác nhận phạm vi, kết quả vẫn là VERIFY_NOTICE_SCOPE.
- ALL_BATCHES không cần lô hoặc đối chiếu cặp ngày theo lô. Khi cả hai phía có thông tin, đối chiếu quy cách, nhà sản xuất, bên chịu trách nhiệm và mô tả phạm vi. Cần xác nhận danh tính và phạm vi. Nếu có hồ sơ đúng lô cùng tồn tại với hồ sơ toàn sản phẩm, yêu cầu xác minh MULTIPLE_SCOPE_RECORDS. Nhiều thông báo toàn sản phẩm cũng cần phân giải riêng. Hồ sơ có điều kiện hoặc review không tự hỗ trợ MATCHED.
- Ngoài sáu trường hiện có, caller có thể chủ động truyền `responsible_company` và `geographic_scope` trong corrections để đối chiếu khi có thông tin từ nguồn. Giá trị địa lý là mô tả phạm vi đang xác minh; hai mô tả khác nhau yêu cầu xem lại. App không suy vị trí người dùng hoặc phân giải địa danh. Các cờ chỉ nhận boolean True thực sự từ confirmations. OCR và tra cứu thủ công giữ nguyên điều kiện riêng của từng nguồn.
- Khi danh tính đã khớp chính xác một sản phẩm và người dùng xác nhận tên, lô, phạm vi, lô của một sản phẩm khác có thể xuất hiện trong candidates dù kết quả là VERIFIED_LOT_ABSENT_FROM_SNAPSHOT. TV4 nên tiếp tục hiển thị riêng danh sách ứng viên và evidence. TV3 tiếp tục tăng version khi dữ liệu đổi. Fixture `decision_uncertain_lot_only.json` minh họa trường hợp chỉ trùng lô.

### 4.8 Xác nhận một bước, phạm vi theo hồ sơ, ứng viên gần (v0.8)

Chỉ đổi `matching_app.AppMatcher` (cây quyết định riêng của app, `AppMatcher.match`), `app_contract`, `app_api`, mock và app. `matching.RecallMatcher` (DSC, M2 oracle) và mọi artifact nghiên cứu giữ nguyên.

**Xác nhận (app).** Trang xác minh và tra cứu không còn ô tick. Nút "Xác nhận thông tin và đối chiếu" (`action=confirm`) xác nhận tên và mã lô đang hiển thị; ô trống thì không được xác nhận. Nút "Đối chiếu khi chưa xác nhận" (`action=unconfirmed`) là nút mặc định khi bấm Enter. Thiếu hoặc sai `action` → form lỗi 400. App lưu kèm giá trị đã xem (`identity_value`, `batch_value`). Mỗi lần đối chiếu lại, một cờ chỉ bật nếu giá trị đang dùng vẫn bằng giá trị đã xem, nên sửa sau khi xác nhận làm mất xác nhận cũ. Không có lựa chọn nào xác nhận phạm vi.

**Hồ sơ không nêu điều kiện.** Nếu hồ sơ duy nhất không có đơn vị, nhà sản xuất, địa bàn hay quy cách, app không hỏi câu chung chung: hiện nguồn, giữ `UNCERTAIN`, từ chối câu trả lời (400). Snapshot 06/12/2026 không có hồ sơ clean/supplement nào như vậy (0/275).

**Phạm vi.** Chỉ hỏi khi decision là `VERIFY_NOTICE_SCOPE`, `SCOPE_NOT_APPLICABLE` hoặc `SCOPE_UNDETERMINED` với đúng một hồ sơ trong `evidence`. Trang kết quả hiện hồ sơ đó, link nguồn và các điều kiện có trong hồ sơ (đơn vị chịu trách nhiệm/nhập khẩu, nhà sản xuất, địa bàn, quy cách; không suy diễn). Người dùng chọn "Phù hợp" / "Không phù hợp" / "Chưa xác định" (POST `scan/result/<id>/scope/`, CSRF). App gửi `confirmations["scope"] = scope_answer(record_id, dataset_version, answer)`.
- `APPLIES` → engine chạy lại toàn bộ cây quyết định. `MATCHED` chỉ khi mọi điều kiện khác vẫn thỏa (khớp chính xác, không xung đột thuộc tính, không review/có điều kiện, OCR đã xác nhận tên và lô).
- `NOT_APPLICABLE` → `UNCERTAIN SCOPE_NOT_APPLICABLE`; `UNKNOWN` → `UNCERTAIN SCOPE_UNDETERMINED`. Không bao giờ `NOT_MATCHED`.
- Câu trả lời cho hồ sơ khác, hoặc phiên bản dữ liệu khác, bị bỏ: decision hỏi lại. App từ chối (400) câu trả lời không khớp hồ sơ hay phiên bản đang hiện. Gửi lại form xác minh thì câu trả lời cũ bị xóa.
- Hồ sơ review và hồ sơ có điều kiện dừng ở chốt chặn trước bước phạm vi, nên không bao giờ được hỏi và không thể thành `MATCHED`.

**Thứ tự cây quyết định của app** (khác DSC ở các bước in đậm):
1. Thiếu tên → `MISSING_OR_UNVERIFIED_PRODUCT`; trạng thái trường mơ hồ → `AMBIGUOUS_INPUT`; thị trường → `MARKET_NOT_VERIFIED`.
2. Chốt chặn (`_guard`): `CONDITIONAL_SCOPE_REVIEW`, `SOURCE_REVIEW_REQUIRED`, `ATTRIBUTE_CONFLICT`, `MULTIPLE_SCOPE_RECORDS`.
3. Hồ sơ toàn sản phẩm: chưa xác nhận tên → `VERIFY_PRODUCT_AND_LOCAL_SCOPE`; nhiều hồ sơ → `MULTIPLE_SCOPE_RECORDS`; **một hồ sơ → bước phạm vi**.
4. Thiếu lô → `MISSING_BATCH`. Lô khớp chính xác hồ sơ review → `SOURCE_REVIEW_REQUIRED`.
5. Khớp chính xác hồ sơ clean: xung đột → `ATTRIBUTE_CONFLICT`; nhiều hồ sơ → `MULTIPLE_EXACT_RECORDS`; **OCR chưa xác nhận tên và lô → `VERIFY_OCR_IDENTITY_AND_BATCH` (trước bước phạm vi)**; **còn lại → bước phạm vi**.
6. **Không khớp chính xác, còn ứng viên của cùng sản phẩm hoặc tên gần, hoặc hồ sơ mang đúng mã lô đã gõ dưới một tên chứa mọi từ đã gõ (gõ thiếu tên: "HAGASCONE" cho "HAGASCONE FORTE") → `UNCERTAIN NEAR_CANDIDATES_VERIFY`, kể cả khi đã xác nhận.**
7. Tên có trong dữ liệu, tên và lô đã xác nhận → `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT`. **Không cần câu trả lời phạm vi** (không có hồ sơ nào để đọc phạm vi).
8. Còn ứng viên khác (sản phẩm khác cùng lô) → `NEAR_CANDIDATES_VERIFY`; OCR chưa xác nhận → `VERIFY_OCR_FIELDS`; còn lại → `NOT_MATCHED NO_EXACT_RECORD_IN_SNAPSHOT`.

**Ứng viên gần.** Luật tạo ứng viên không đổi so với mục 4.6 (một thao tác sửa, hoặc cùng `lot_shape`; tên gần KI-15), nhưng áp dụng cả khi lô đã xác nhận. Không thay O/0, I/1; ứng viên không bao giờ thành evidence.

**Khác với pipeline nghiên cứu (DSC).** `RecallMatcher` kiểm phạm vi trước tên/lô OCR, và trả `VERIFIED_LOT_ABSENT` trước khi xét ứng viên. Đo trên snapshot 06/12/2026 (227 lô clean, 3.091 cặp đột biến một ký tự: đổi ký tự dễ nhầm, xóa một ký tự, thay một chữ số; tên đúng, tên + lô đã xác nhận, `MANUAL`, chưa trả lời phạm vi): DSC M2 đủ ba cờ cho `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT` 3.074 cặp; app v0.8 cho 0 `NOT_MATCHED`. Cụ thể: 3.074 `UNCERTAIN NEAR_CANDIDATES_VERIFY`, 16 `VERIFY_NOTICE_SCOPE` (đột biến trùng lô thật khác của cùng sản phẩm), 1 `MULTIPLE_EXACT_RECORDS`. Lệnh: `python src/evaluation/lot_mutations.py --out artifacts/metrics/lot_mutations_v08/lot_mutations_v1.json`. Các script đánh giá cũ (`matching_app.py`, `e2e_mini.py`, `equivalence.py`) gọi qua `decide_as_user`: cờ `scope_verified=True` cũ được phát lại thành câu trả lời `APPLIES` cho hồ sơ đang hiện. Artifact cũ không chạy lại, không ghi đè.

**Đo chi tiết (rà soát 11/12, `--detailed`, `artifacts/metrics/lot_mutations_v08/lot_mutations_v2.json`).** 3.091 cặp (3.018 cặp tên + lô khác nhau; chỉ loại trùng trong cùng một hồ sơ). App: 3.091 `UNCERTAIN`, 0 `MATCHED`, 0 `NOT_MATCHED`, 0 lỗi kỹ thuật. Hồ sơ gốc có trong `candidates` 3.091/3.091; ứng viên mỗi ca: trung vị 1, tối đa 10 (giới hạn 10, 110 ca chạm giới hạn). Đột biến trùng một lô thật khác: cùng sản phẩm 15 (14 `VERIFY_NOTICE_SCOPE` cho đúng hồ sơ trùng, 1 `MULTIPLE_EXACT_RECORDS`), chỉ trùng lô của sản phẩm khác 251. Ca đối chứng trên 227 hồ sơ clean: lô đúng chưa trả lời phạm vi 215 `VERIFY_NOTICE_SCOPE`, 10 `MULTIPLE_EXACT_RECORDS` (hồ sơ trùng tên + lô), 2 `SOURCE_REVIEW_REQUIRED` (cùng tên + lô có hồ sơ review); trả lời "Phù hợp" 215 `MATCHED`; "Không phù hợp" 215 `SCOPE_NOT_APPLICABLE`; lô khác hẳn `ZQ9999999` 227 `NOT_MATCHED VERIFIED_LOT_ABSENT`; tên sai + lô đúng 227 `UNCERTAIN`; 11 hồ sơ review + "Phù hợp" 11 `SOURCE_REVIEW_REQUIRED`; 1 hồ sơ có điều kiện + "Phù hợp" `CONDITIONAL_SCOPE_REVIEW`; 47 hồ sơ toàn sản phẩm + "Phù hợp" 45 `MATCHED`, 2 `MULTIPLE_SCOPE_RECORDS`. Benchmark `matching_controlled.csv` v0.7 → v0.8 (`benchmark_v07_vs_v08.json`): test 1.800 ca và development 470 ca không đổi trạng thái ca nào; dò KI-07 (227 tên bỏ từ cuối, đã xác nhận) 3 ca `NOT_MATCHED` → `UNCERTAIN`, còn 0 `NOT_MATCHED`.

**Hàm trợ giúp** (`src/modeling/app_contract.py`): `scope_answer`, `bound_scope_answer`, `decide_with_scope_answer` (mô phỏng hai bước cho test, fixtures), `decide_as_user` (bộ chuyển cho test và script viết trước v0.8).

### 4.7 Hồ sơ cùng số lô để tham khảo (v0.6)

Mọi decision có khóa `batch_references`: các hồ sơ clean hoặc review có mã lô bằng mã lô trong query (so chính xác, giữ số 0 đầu, bỏ qua hoa/thường, không đổi O/0), trừ hồ sơ đã có trong `evidence`; xếp theo độ giống tên rồi `record_id`, tối đa 20; mỗi phần tử có 16 khóa evidence cộng `name_similarity`. Rỗng nếu không có mã lô hoặc không hồ sơ nào trùng.

- Chỉ để tham khảo: không bao giờ đổi `status`, `reason`, và không phải bằng chứng khớp. Ví dụ tên `Nestlé NAN INFINIPRO A2 1 400g` + lô `51700017C2`: vẫn `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT`, `batch_references` = [VN-B015].
- UI (trang kết quả) hiện mục "Hồ sơ thu hồi có cùng số lô – tham khảo" khi `status` khác `MATCHED`, bỏ hồ sơ đã hiện ở bằng chứng hoặc hồ sơ gần giống.
- Test: `tests/modeling/test_lot_guard.py`, `tests/scanner/test_scanner_dates_batch_refs.py`.

## 5. `load_recall_dataset` (T3.01 · TV3)

```python
def load_recall_dataset() -> dict   # {"clean": [...], "review": [...], "supplement": [...], "version": str}
```

Định dạng chung cho cả hai adapter: CSV (`src/modeling/csv_dataset.py`, TV2) và DB (`app/recalls/repository.py`, TV3).

- **R3 · Khóa và kiểu.** Mỗi nhóm là `list[dict]`, mỗi dict có đúng 62 khóa là tên cột của `data/processed/recall_batch_*.csv` (ba tệp cùng header, danh sách ở cuối mục). Mọi giá trị là `str`, ô thiếu là `""`, không có `None`.
- **R2 · Mã lô.** `batch_number`, `batch_key` luôn là chuỗi, giữ số 0 đầu. DB không dùng `IntegerField`. Snapshot có 170/227 mã lô clean và 7/11 mã lô review bắt đầu bằng `0`.
- **R1 · Cột dẫn xuất.** Giữ nguyên các cột `*_key`, `*_norm` từ CSV DSC. Khi thêm hoặc sửa hồ sơ, tính lại bằng đúng logic chuẩn hóa có trong repo (`src/utils/data_utils.py`: `name_key`, `batch_key`, `iso_date`; `src/preprocessing/recall_preprocessing.py`). Không tự viết lại normalization.
- **R4 · Định danh.** `record_id` nguồn là định danh unique và là khóa upsert khi import. ID Django chỉ dùng nội bộ, không xuất hiện trong dict. Snapshot: `record_id` duy nhất trong từng tệp và không trùng giữa ba tệp (`VN-B…` cho clean và review, `VN-S…` cho supplement).
- **R5 · Phân nhóm.**
  - `clean` và `supplement` chỉ lấy dòng đang hoạt động (`is_active`).
  - `review` lấy mọi dòng chưa `rejected`.
  - Không tự động chuyển review sang clean.
  - Hồ sơ review không bao giờ là căn cứ `MATCHED` (mục 4.5).
- **R6 · Phiên bản.**
  - `DatasetState.version` là số nguyên tăng dần.
  - Adapter CSV trả `csv-<snapshot>` (`csv-2026-12-06`); adapter DB trả `<snapshot_label>#<DatasetState.version>`.
  - Version chỉ đổi khi dữ liệu đối sánh thay đổi thành công, và được cập nhật cùng transaction với thay đổi đó.
  - Engine cache matcher theo version, so sánh như chuỗi, không phân tích cấu trúc.
- **Phạm vi trong snapshot.** Clean và review chỉ có `SPECIFIC_BATCH`. Supplement có `ALL_BATCHES` (47 dòng) và `CONDITIONAL` (1 dòng). `batch_key` của supplement luôn rỗng, và điều đó là hợp lệ.
- **Số dòng snapshot 06/12/2026:** clean 227, review 11, supplement 48.

### 5.1 Yêu cầu với import và Admin (TV3)

- **Validation import** xét theo nhóm (`clean`, `review`, `supplement`) và theo `recall_scope`.
  - "Thiếu mã lô" chỉ là lỗi với dòng `SPECIFIC_BATCH` thuộc clean.
  - Không bỏ dòng review, hay dòng `ALL_BATCHES` / `CONDITIONAL`, chỉ vì thiếu mã lô.
- **Admin** không tự động đưa hồ sơ chưa đủ điều kiện vào clean. Thao tác "Duyệt đưa vào clean" phải:
  - qua kiểm tra nghiệp vụ (danh sách cụ thể do TV3 chốt ở T3.05, ghi vào `docs/DATA_SCHEMA.md`);
  - tính lại cột dẫn xuất theo R1;
  - tăng `DatasetState.version` trong cùng transaction.

### 5.2 Danh sách 62 cột (thứ tự trong CSV)

`record_id`, `recall_id`, `product_name`, `product_category`, `brand`, `package_size`, `batch_number`, `manufacture_date`, `expiry_date`, `date_label`, `manufacturer`, `responsible_company`, `declaration_number`, `declaration_date_raw`, `barcode`, `recall_scope`, `market`, `geographic_scope`, `notice_date`, `notice_month`, `document_number`, `issuing_authority`, `recall_type`, `recall_reason`, `recall_start_date`, `recall_end_date`, `status_as_of_snapshot`, `source_url`, `secondary_source_url`, `source_locator`, `verification_note`, `matching_eligible`, `retrieved_at`, `source_file`, `source_row`, `source_description_raw`, `manufacture_date_raw`, `expiry_date_raw`, `quality_flag`, `source_table`, `product_key`, `batch_key`, `batch_candidate_key`, `manufacturer_key`, `package_key`, `manufacture_date_norm`, `manufacture_date_state`, `expiry_date_norm`, `expiry_date_state`, `notice_date_norm`, `notice_date_state`, `notice_month_norm`, `batch_length`, `batch_pattern`, `leading_zero`, `date_order_issue`, `mfg_after_notice`, `source_eligible`, `duplicate_candidate`, `same_product_batch_multiple_rows`, `preprocessing_review_reason`, `matching_eligible_clean`

Cách lưu các cột trong DB (model nào, bảng nào) do T3.03 quyết và ghi ở `docs/DATA_SCHEMA.md`. Hợp đồng chỉ ràng buộc dict mà hàm trả ra.

## 6. `EngineError`

`EngineError(code: str, message: str)`, định nghĩa một lần ở `src/modeling/app_contract.py`; `app_api` và `app_api_mock` cùng dùng lớp này, nên `engine_client.py` chỉ cần `from src.modeling.app_contract import EngineError` và bắt một lớp duy nhất dù đang chạy engine nào. `EngineError` có `.code`, `.message`, `.to_dict()`; mã ngoài bảng dưới bị từ chối (`ValueError`). App bắt lỗi này và hiển thị trang lỗi riêng. Lỗi kỹ thuật **không bao giờ** được chuyển thành `NOT_MATCHED` hay bất kỳ trạng thái nào khác (quy tắc 1).

| `code` | Khi nào | Ai ném |
| --- | --- | --- |
| `INVALID_IMAGE` | Ảnh không mở được, sai kiểu, quá 10 MB, hoặc quá 4 ảnh | `extract_images` |
| `OCR_FAILED` | Engine OCR lỗi khi chạy | `extract_images` |
| `ARTIFACTS_MISSING` | Thiếu model hoặc tệp engine cần (ví dụ máy offline chưa tải model) | `extract_images`, `decide` |
| `DATASET_EMPTY` | Dataset đúng định dạng nhưng cả ba nhóm rỗng | `decide` |
| `DATASET_INVALID` (v0.2) | Dataset sai hợp đồng mục 5: thiếu nhóm hoặc thiếu khóa, giá trị không phải `str`, `version` rỗng, `record_id` trùng | `decide`; kiểm một lần cho mỗi `version` |
| `DATASET_LOAD_FAILED` (v0.2) | Không đọc được dữ liệu: lỗi IO hoặc CSV hỏng (adapter CSV), lỗi truy vấn DB (adapter DB) | Adapter CSV ném trực tiếp. Với DB: `app/scanner/engine_client.py` (TV4) bọc mọi exception của `recalls.repository.load_recall_dataset()` thành mã này, vì `app/recalls` không import `src.modeling` |

## 7. Mock và fixtures

Đã có từ T2.03. Chỉ dùng khi `RECALLLENS_ENGINE=mock`; UI phải hiển thị nhãn "DỮ LIỆU MÔ PHỎNG" (quy tắc 9).

### 7.1 Mock engine — `src/modeling/app_api_mock.py`

Cùng chữ ký mục 3–4. Không nạp model OCR, chạy tức thì, kết quả tất định.

- `extract_images(images, variant="original")`: kiểm 1–4 ảnh PIL (sai → `EngineError("INVALID_IMAGE")`), bỏ qua nội dung ảnh. Trả về `{ocr_lines, fields, "mock": true}`, trong đó `fields` do hàm `extract` thật tạo từ 6 dòng OCR giả cố định: "SẢN PHẨM MẪU A", lô `0725`, NSX 2026-01-01, HSD 2027-01-01, 500 g, CÔNG TY MẪU.
- `decide(...)`: đi đúng các bước của wrapper thật (`to_query`, cờ chỉ từ `confirmations`, `RecallMatcher` M2 thật, chốt chặn review mục 4.5). Khác bản thật ở ba điểm:
  - luôn đối sánh với bộ dữ liệu mẫu `MOCK_DATASET` (= `dataset_min.json`);
  - `dataset` truyền vào chỉ được kiểm hợp lệ (`DATASET_INVALID`, `DATASET_EMPTY`), không dùng để đối sánh;
  - `snapshot` = `"mock"`, `dataset_version` = `"fixture-1"`, mọi decision có `"mock": true`.
- Mã lô `ERR` (sau khi sửa) → `EngineError("OCR_FAILED")`, để thử trang lỗi.

Dữ liệu mẫu và kết quả theo thao tác người dùng (OCR, chưa sửa tên trừ khi ghi rõ):

| Tên sản phẩm | Mã lô | Nhóm, phạm vi | Đủ 3 cờ xác nhận | Thiếu cờ |
| --- | --- | --- | --- | --- |
| SẢN PHẨM MẪU A | `0725` | clean, `SPECIFIC_BATCH` | `MATCHED EXACT_IDENTITY_BATCH_SCOPE` (v0.8: sau khi trả lời "Phù hợp"; trước đó `VERIFY_NOTICE_SCOPE`) | `UNCERTAIN VERIFY_OCR_IDENTITY_AND_BATCH` |
| SẢN PHẨM MẪU A | `O725` | — | v0.8: `UNCERTAIN NEAR_CANDIDATES_VERIFY`, ứng viên `0725` | `UNCERTAIN NEAR_CANDIDATES_VERIFY` (ứng viên `0725`) |
| SẢN PHẨM MẪU A | `9999` | — | `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT` | `UNCERTAIN VERIFY_OCR_FIELDS` |
| SẢN PHẨM MẪU A | rỗng | — | `UNCERTAIN MISSING_BATCH` | như bên trái |
| BÁNH QUY MẪU B | `0001` | clean, `SPECIFIC_BATCH` | `MATCHED EXACT_IDENTITY_BATCH_SCOPE` | như dòng `0725` |
| SỮA BỘT MẪU C | `0042` | review | `UNCERTAIN SOURCE_REVIEW_REQUIRED` | như bên trái |
| NƯỚC TƯƠNG MẪU D | (không cần) | supplement, `ALL_BATCHES` | `MATCHED ALL_BATCHES_SCOPE_VERIFIED` | `UNCERTAIN VERIFY_PRODUCT_AND_LOCAL_SCOPE` |
| KẸO DẺO MẪU E | (không cần) | supplement, `CONDITIONAL` | `UNCERTAIN CONDITIONAL_SCOPE_REVIEW` | như bên trái |

Với `input_source="MANUAL"`, khớp chính xác không cần cờ tên và lô, chỉ cần câu trả lời phạm vi "Phù hợp" (v0.8), như engine thật. Cột "Đủ 3 cờ" từ v0.8 nghĩa là: xác nhận tên + lô, rồi trả lời "Phù hợp" khi được hỏi.

### 7.2 Fixtures — `tests/fixtures/engine/`

Toàn bộ là dữ liệu giả: tên chứa "MẪU", số văn bản `VB-MẪU-…`, URL `https://example.invalid/…`. Sinh lại bằng `python tests/fixtures/engine/generate.py`; `tests/modeling/test_fixtures.py` báo lỗi nếu tệp lệch mock hoặc lệch hợp đồng.

| Tệp | Nội dung |
| --- | --- |
| `dataset_min.json` | Dataset đúng mục 5: clean 2 dòng (lô `0725`, `0001`), review 1 dòng (`0042`), supplement 2 dòng (`ALL_BATCHES`, `CONDITIONAL`); `version` = `fixture-1` |
| `ocr_fields_matched.json` | Kết quả `extract_images` mock |
| `decision_matched.json` | `0725`, xác nhận tên + lô rồi trả lời "Phù hợp" → `MATCHED EXACT_IDENTITY_BATCH_SCOPE` |
| `decision_not_matched.json` | `9999`, đủ cờ → `NOT_MATCHED VERIFIED_LOT_ABSENT_FROM_SNAPSHOT` |
| `decision_uncertain_0725_o725.json` | `O725`, chưa xác nhận → `UNCERTAIN NEAR_CANDIDATES_VERIFY`, ứng viên `0725` (khoảng cách 1) |
| `decision_uncertain_missing_batch.json` | lô rỗng → `UNCERTAIN MISSING_BATCH` |
| `decision_uncertain_review_record.json` | SỮA BỘT MẪU C, `0042` → `UNCERTAIN SOURCE_REVIEW_REQUIRED` |
| `decision_uncertain_conditional.json` | KẸO DẺO MẪU E → `UNCERTAIN CONDITIONAL_SCOPE_REVIEW` |
| `decision_uncertain_o725_confirmed.json` | v0.8: `O725`, tên + lô đã xác nhận → `UNCERTAIN NEAR_CANDIDATES_VERIFY`, ứng viên `0725` |
| `decision_uncertain_scope_question.json` | v0.8: `0725`, tên + lô đã xác nhận, chưa trả lời phạm vi → `UNCERTAIN VERIFY_NOTICE_SCOPE` |
| `decision_uncertain_scope_not_applicable.json` | v0.8: trả lời "Không phù hợp" → `UNCERTAIN SCOPE_NOT_APPLICABLE` |
| `decision_uncertain_scope_undetermined.json` | v0.8: trả lời "Chưa xác định" → `UNCERTAIN SCOPE_UNDETERMINED` |
| `engine_error_ocr_failed.json` | `{"code": "OCR_FAILED", "message": ..., "mock": true}` |

## 8. Kiểm thử bắt buộc

Hai loại kiểm thử dưới đây tách riêng file và riêng lệnh chạy: (a) kiểm tra tương đương CSV–DB, (b) kiểm tra hành vi mới của wrapper. Kết quả mới ghi vào thư mục có hậu tố phiên bản; không ghi đè artifacts DSC (quy tắc 8).

### 8.1 Contract test — TV2, `tests/modeling/`

Chạy được trên bất kỳ dict nào do `load_recall_dataset()` trả ra: adapter CSV ở T2.05, adapter DB ở T2.07.
- Đủ 3 nhóm và `version`; mỗi bản ghi đủ 62 khóa, đúng tên.
- Mọi giá trị kiểu `str`; ô thiếu là `""`, không có `None`.
- Mã lô có số 0 đầu được giữ nguyên (đếm khớp 170 clean, 7 review; lô `"0001"` nếu có).
- `record_id` unique trong và giữa các nhóm.
- Cột dẫn xuất (`*_key`, `*_norm`) bằng đúng giá trị CSV với cùng `record_id`.
- Số dòng theo nhóm khớp snapshot (227 / 11 / 48); `recall_scope` đúng nhóm.
- `version` đúng định dạng của adapter.

### 8.2 Kiểm tra hành vi wrapper — TV2, `tests/modeling/` (file riêng)

- Cờ chỉ lấy từ `confirmations`: có `corrections` nhưng không có `confirmations` thì kết quả không được là `MATCHED`.
- Chốt chặn review (mục 4.5): dòng review `ALL_BATCHES` đủ cờ → `UNCERTAIN SOURCE_REVIEW_REQUIRED`.
- `input_source="MANUAL"`; giá trị lạ → `ValueError`.
- Mỗi mã `EngineError` ở mục 6 có ít nhất một test; dataset hỏng → `DATASET_INVALID`, không bao giờ là `NOT_MATCHED`.
- Hồi quy `analyze_images` cũ cho cùng kết quả trên 2–3 ca.

### 8.3 Repository và import — TV3, `tests/recalls/`

Import hai lần không nhân đôi; upsert theo `record_id`; mã lô giữ số 0 đầu; validation theo nhóm và `recall_scope` (mục 5.1); version tăng đúng một lần mỗi thay đổi thành công và không tăng khi rollback; duyệt review sang clean qua kiểm tra nghiệp vụ.

### 8.4 Tương đương CSV–DB — T2.07

- **Điều kiện so sánh:** cùng bộ query, cùng phiên bản engine (cùng git SHA), dataset lấy từ CSV và từ DB (snapshot thật đã import).
- **Bộ ca:**
  - toàn bộ 1.800 ca split `test` trong `data/benchmark/matching_controlled.csv`;
  - ca bổ sung cho các nhánh benchmark không phủ: 1.800 ca test chỉ tham chiếu 180 hồ sơ clean, 0 hồ sơ review, 0 hồ sơ supplement, và mọi ca đều `scope_verified=True`.
  - Ca bổ sung tối thiểu: khớp chính xác dòng review; dòng supplement `ALL_BATCHES` có và không có xác nhận; dòng `CONDITIONAL`; ca thiếu cờ xác nhận.
- **Tiêu chí:** không có sai lệch nghiệp vụ do nguồn dữ liệu. Với mọi ca, hai bên phải trùng `status`, `reason`, tập `record_id` trong `evidence` và danh sách `record_id` trong `candidates`. Mỗi sai lệch được liệt kê theo `case_id`.
- **Đầu ra:** `artifacts/metrics/equivalence_csv_db_v1/` (mới).

## 9. Quyết định nhóm 09/12/2026 (tóm tắt)

| Mục | Quyết định |
| --- | --- |
| Kiến trúc | Django + SQLite, Modular Monolith; giữ pipeline DSC, thêm lớp tích hợp |
| R1–R6 | Như mục 5 |
| Cờ xác nhận | Chỉ từ `confirmations`; `analyze_images` cũ giữ nguyên |
| Chốt chặn review | Mục 4.5; lỗi gốc ghi ở `docs/KNOWN_ISSUES.md` |
| Mã lỗi mới | `DATASET_INVALID`, `DATASET_LOAD_FAILED` |
| `input_source` | Keyword-only, mặc định `OCR`, hỗ trợ `MANUAL`; mock và thật cùng chữ ký |
| `tests/webapp` | Lỗi import do `conftest.py`; xác định chủ và cách xử lý, không xóa hay bỏ qua test (xem `docs/KNOWN_ISSUES.md`) |
| Triển khai | Cập nhật tài liệu trước khi sửa code; giữ phạm vi vai; chỉ tick task khi có bằng chứng và SHA; không xác nhận thay người khác |

## 10. Lịch sử

| Phiên bản | Ngày | Thay đổi |
| --- | --- | --- |
| v0.1 | 09/12/2026 | Bản đầu, viết từ code tại `0c73210` (T2.02 + T3.01). |
| v0.2 | 09/12/2026 | Theo văn bản nhóm "Xác nhận hợp đồng tích hợp DSC – SSIIC": R1–R6 đã thống nhất (mục 5); `decide` thêm `*, input_source`, cờ chỉ từ `confirmations`, chốt chặn review (mục 4.5); thêm `DATASET_INVALID`, `DATASET_LOAD_FAILED` (mục 6); yêu cầu import và Admin (mục 5.1); kế hoạch kiểm thử (mục 8); mục kiến trúc (mục 0). |
| v0.3 | 09/12/2026 | T2.03: `EngineError` và hằng số hợp đồng đặt chung ở `src/modeling/app_contract.py` (mục 6); mock engine và 9 fixture (mục 7). Không đổi chữ ký, mã trạng thái, mã lý do hay R1–R6. |
| v0.4 | 11/12/2026 | Gợi ý cho số lô, NSX, HSD không có nhãn (mục 3.2); chốt chặn số lô KI-07 (mục 4.6). Không đổi chữ ký, mã trạng thái, mã lý do; mock và fixtures không đổi. |
| v0.5 | 11/12/2026 | M2 riêng cho app, hợp nhất ứng viên và kiểm tra thuộc tính/phạm vi (mục 4.6). |
| v0.6 | 11/12/2026 | Hàm `parse_date` (mục 3.3) ở `app_api`, `app_api_mock`, `engine_client`; khóa `batch_references` (mục 4.7, cả mock; 6 fixture decision thêm khóa này); ngày dạng có dấu cách/viết liền vào `candidates` (mục 3.2). Gộp trên v0.5 của Hội (`AppMatcher`), bỏ chốt chặn số lô v0.4 vì `AppMatcher` đã lấy ứng viên theo số lô. |
| v0.8 | 11/12/2026 | Xác nhận một bước gắn giá trị đã xem; phạm vi trả lời theo hồ sơ + phiên bản dữ liệu (`confirmations["scope"]`); hai mã lý do `SCOPE_NOT_APPLICABLE`, `SCOPE_UNDETERMINED`; lô gần luôn là ứng viên kể cả khi đã xác nhận; `VERIFIED_LOT_ABSENT` không cần phạm vi nhưng nhường cho ứng viên gần (mục 4.8). 4 fixture mới. Tây làm theo quyết định của người dùng; chờ Kim (TV2) và Tiên (TV4) review. |
