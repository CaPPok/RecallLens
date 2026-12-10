# SPEC_SEED — bối cảnh và yêu cầu rút gọn cho agent

Tóm tắt từ đặc tả v1.0 (HUIT_2026), thể lệ cuộc thi ký 25/11/2026 và tài liệu kế hoạch ngày 08/12/2026. Chỉ dùng để làm việc; đặc tả đầy đủ vẫn là nguồn gốc. Quy tắc bất biến nằm ở `AGENTS.md` mục 2.

## 1. Cuộc thi và lịch

| Mốc | Thời gian | Ghi chú |
| --- | --- | --- |
| Hạn đăng ký | hết 08/12/2026 | Trưởng nhóm nộp qua biểu mẫu của BTC (Điều 5) |
| Vòng loại | Thứ Bảy 12/12/2026, 07:30–11:30, Hội trường C, HUIT | Báo cáo ngắn, slide, trình bày ý tưởng và demo/prototype; chọn tối đa 12–15 đội |
| Chung kết | Thứ Sáu 08/01/2027, 07:30–11:30 | 7–10 phút thuyết trình kèm demo, 3–5 phút vấn đáp; chọn 6 đội xếp giải |
| Giám khảo | 5 người mỗi vòng | 3 trong trường, 2 ngoài trường |
| Tiêu chí (Điều 8) | thang 100, 5 nhóm | (1) Phân tích bài toán và tính cấp thiết; (2) Smart và Innovation; (3) Chất lượng kỹ thuật và mức độ hoàn thiện; (4) Khả thi, giá trị ứng dụng, định hướng phát triển; (5) Báo cáo, thuyết trình, demo, vấn đáp. Biểu điểm chi tiết do BTC công bố trước ngày chấm |

Thể lệ còn có: sản phẩm chưa từng đạt giải ở cuộc thi học thuật tương đương trở lên (Điều 6); BTC có quyền kiểm tra mã nguồn và dữ liệu; Điều 2.4 yêu cầu trung thực học thuật, không vi phạm bản quyền, tuân thủ quy định về trùng lặp và dùng công cụ AI.

Đặc tả cũ ghi vòng loại 13/12 và chung kết 17/01. Dự án dùng ngày của thể lệ (12/12 và 08/01) và chờ BTC xác nhận. Mốc nội bộ: feature freeze 11/12 12:00, tag `demo-ssiic-v0.1` 11/12 18:00, khóa code cứng 11/12 21:30.

## 2. Dữ liệu (snapshot 06/12/2026)

| Tệp | Số dòng | Ý nghĩa |
| --- | --- | --- |
| `data/processed/recall_batch_clean.csv` | 227 | Hồ sơ theo lô, đủ điều kiện đối sánh sơ bộ |
| `data/processed/recall_batch_review.csv` | 11 | Hồ sơ theo lô cần rà soát; không dùng làm căn cứ MATCHED |
| `data/processed/recall_supplement.csv` | 48 | Bổ sung: 47 toàn sản phẩm, 1 có điều kiện |

- Tổng dòng: 238 (clean + review) + 48 = 286. Không suy ra có 286 lô đủ điều kiện.
- Ảnh và nhãn: 600 cặp ViFoodLabel V2 (CC BY-NC 4.0). Benchmark 2.270 = 470 dev + 1.800 test. OCR mới chạy thử trên 16 ảnh dev (61 lượt suy luận), chưa có chỉ số đầu-cuối.
- Snapshot nghiên cứu nằm ngoài DB vận hành và không bị ghi đè.
- Schema các CSV chưa được ghi lại ở đâu cả; T3.03 đọc header thật và ghi `docs/DATA_SCHEMA.md`.

Mô hình dữ liệu vận hành (đề xuất):

| Entity | Thuộc tính chính | Ghi chú |
| --- | --- | --- |
| Product | product_name, product_key, manufacturer, package_size, responsible_company | Tên không phải khóa duy nhất |
| RecallNotice | document_number, authority, published_date, source_url, source_locator, reason | Giữ nguồn và điều kiện gốc |
| RecallRecord | record_id nguồn, FK Product, FK RecallNotice, batch_number và batch_key (chuỗi), ngày raw và chuẩn hóa, recall_scope, geographic_scope, status_as_of_snapshot, review_status, is_active, version | Khóa upsert là record_id nguồn |
| ImportRun | thời gian, hash tệp, số dòng hợp lệ, trùng, lỗi | Truy vết import |
| DatasetState | snapshot_label, version, updated_at | Một dòng; tăng khi dữ liệu đổi |

Quy tắc import: dry-run báo số hợp lệ, trùng, lỗi nguồn, lỗi mã và ngày trước khi ghi; transaction và rollback khi lỗi nghiêm trọng; mã lô là chuỗi, giữ số 0 đầu; import hai lần không nhân đôi; dòng review và hồ sơ có điều kiện chỉ để yêu cầu xác minh; vô hiệu hóa bằng `is_active`, không xóa cứng; sao lưu DB trước import và migration.

## 3. Phạm vi P0 cho vòng loại

Lát cắt dọc: chọn hoặc chụp ảnh → OCR trên server → xác nhận hoặc sửa → đối sánh với DB thật → trang kết quả ba trạng thái.

| ID (đặc tả v1.0) | Chức năng | Quyết định | Chủ chính |
| --- | --- | --- | --- |
| FR01 | Trang chủ, hướng dẫn, phạm vi snapshot, nguồn; mobile-first | Làm | TV4 |
| FR02 | Chụp camera sau hoặc chọn ảnh; nhiều ảnh cùng sản phẩm, preview, xóa, chụp lại | Làm | TV4 |
| FR03 | Gọi OCR thật trên server; loading, lỗi, nhập thủ công | Làm | TV2/TV4 |
| FR04 | Trích xuất tên, mã lô, NSX/HSD, quy cách, nhà sản xuất; giữ raw và trạng thái | Làm | TV2 |
| FR05 | Sửa hoặc xác nhận từng trường, bổ sung ảnh; không tự xác nhận mã gần giống | Làm | TV4/TV2 |
| FR06 | Đối sánh M2 với DB vận hành, theo phạm vi, kể cả nhánh bổ sung | Làm | TV2/TV3 |
| FR07 | Đúng ba trạng thái, lý do, ứng viên, trường cần kiểm tra | Làm | TV2/TV4 |
| FR08 | Số văn bản, URL nguồn, điều kiện đối chiếu, ngày dữ liệu, disclaimer | Làm | TV4 |
| FR09 | Tra cứu thủ công theo tên và mã lô, cùng quy tắc M2 | Làm | TV4/TV2 |
| FR10 | Danh mục thu hồi: tìm, lọc, xem chi tiết | Làm | TV3/TV4 |
| FR11 | Đăng nhập, đăng xuất admin; khách tra cứu không cần đăng nhập | Làm | TV3 |
| FR14 | Quản lý hồ sơ bằng Django Admin, không mở cho khách | Làm | TV3 |
| FR15 | Import ba tập: báo lỗi, dry-run, chống trùng, giữ số 0 đầu | Làm | TV3 |
| FR16 | Thêm, sửa hồ sơ; trạng thái nháp, rà soát, đã duyệt; không kích hoạt hồ sơ mơ hồ | Làm bản rút gọn bằng `review_status` và `is_active` | TV3 |
| FR20 | Data Overview, Data Quality, mô tả tiền xử lý; đúng ngày snapshot và số lượng | Làm | TV1 |
| FR21 | EDA kho thu hồi và EDA ảnh, nhãn; đọc figures và metrics thật | Làm | TV1 |
| FR22 | Modeling và Evaluation M0–M2: TP/FP/TN/FN/AP/AN, Precision, Recall, F1, FPR, FNR, Coverage | Làm | TV1 |
| EV01 | Mini-test đầu-cuối 20–30 ảnh thật (mục 6) | Thêm vào P0 | TV1 + TV2 |
| FR12, FR13 | Tài khoản người dùng, lịch sử tra cứu | Hoãn sau 12/12 | TV3 |
| FR17, FR18, FR23, FR24 | Audit log riêng, dashboard vận hành, so sánh tương tác, error analysis | Hoãn (P1); tạm dùng `LogEntry` của Django Admin | |
| FR19 | Phản hồi, theo dõi sản phẩm, thông báo thu hồi | Không làm (P2) | |

Nếu một cổng trượt, cắt theo thứ tự: chi tiết nâng cao của FR10, rồi phần tương tác của FR22. Không cắt: luồng scanner, tra cứu thủ công, import, đăng nhập admin.

## 4. Yêu cầu phi chức năng (rút gọn)

| ID | Nội dung |
| --- | --- |
| NFR01 | Responsive; kiểm tra 360px, tablet, desktop; không tràn ngang |
| NFR02 | Đo OCR cold và warm trên CPU, báo median, p95 và máy thử; không cam kết "1 giây" |
| NFR03 | Chrome Android, Safari iOS nếu có thiết bị, Chrome/Edge desktop; camera sau ưu tiên, có chọn file dự phòng |
| NFR04 | M2 không tự khẳng định khi thiếu bằng chứng; không dùng "an toàn" cho NOT_MATCHED; không tự đổi O/0, I/1 |
| NFR05 | CSRF cho POST; kiểm quyền server; secrets qua env; `DEBUG=False` khi demo |
| NFR06 | Kiểm loại và nội dung ảnh, tối đa 4 ảnh × 10 MB; ảnh tạm xóa sau xử lý hoặc TTL; không log ảnh hay PII |
| NFR07 | Mã lô là chuỗi; có nguồn văn bản, trạng thái, phiên bản dữ liệu; import dùng transaction |
| NFR08 | Phân quyền module, interface rõ, review PR; không sao chép thuật toán vào app |
| NFR09 | OCR lỗi, DB rỗng, thiếu artifacts, lỗi mạng đều có thông báo riêng; không trả NOT_MATCHED khi xử lý lỗi |
| NFR10 | Snapshot 06/12 và artifacts tách khỏi DB; ghi phiên bản model, dữ liệu, code; lệnh chạy ghi trong docs |
| NFR11 | Khai báo pretrained model, nguồn hồ sơ, ViFoodLabel V2 CC BY-NC 4.0; không commit dataset ZIP hay ảnh riêng tư |
| NFR12 | Sao lưu DB trước import và migration, thử khôi phục; thử trên điện thoại thật; có demo offline dự phòng trên laptop |

Ngưỡng file, số ảnh, mục tiêu hiệu năng và phạm vi trình duyệt là quyết định kỹ thuật đề xuất; xác nhận bằng test thực tế.

## 5. Quy tắc quyết định và thông điệp bắt buộc

| Tình huống | Kết quả |
| --- | --- |
| Tên và mã lô khớp chính xác, đủ phiên bản và phạm vi, người dùng đã xác nhận | `MATCHED` |
| Cùng tên, mã lô khác rõ ràng, đã xác minh | `NOT_MATCHED`, chỉ trong phạm vi snapshot |
| Mã gần giống (0725 và O725), thiếu mã, mâu thuẫn, hồ sơ thuộc nhóm review, phạm vi có điều kiện | `UNCERTAIN`, yêu cầu xác minh |
| OCR lỗi, DB rỗng, thiếu artifacts, lỗi mạng | Lỗi kỹ thuật riêng (`EngineError`), không phải `NOT_MATCHED` |

Thông điệp bắt buộc trên mọi trang kết quả (thay `[ngày/phiên bản]` bằng giá trị thật của dữ liệu đang dùng; câu phủ định này là chỗ duy nhất được chứa chữ "an toàn"):

> Đối chiếu với dữ liệu thu hồi đã thu thập đến [ngày/phiên bản]. Kết quả chưa tìm thấy không xác nhận sản phẩm an toàn hoặc không thuộc thông báo mới. Vui lòng kiểm tra nguồn chính thức khi cần.

Nhãn hiển thị đề xuất: MATCHED "Khớp hồ sơ thu hồi"; NOT_MATCHED "Chưa thấy trong dữ liệu đã thu thập"; UNCERTAIN "Cần xác minh". Phân biệt ba trạng thái bằng chữ và biểu tượng, không chỉ bằng màu.

## 6. Kiểm chứng

### EV01 — mini-test đầu-cuối
20–30 ảnh bao bì thật chụp bằng điện thoại: ít nhất 5 ảnh có số lô phun mực hoặc dập nổi, ít nhất 3 ảnh mờ hoặc lệch, còn lại ảnh rõ; không có người hay thông tin cá nhân. Hội gán nhãn tay, Tiên kiểm lại 10 ảnh bất kỳ. Ảnh và nhãn nằm ngoài git. Kim chạy `extract_images` + `decide`, ghi kết quả có version vào `artifacts/metrics/e2e_mini_v1/` (không ghi đè artifacts DSC). Báo: tỷ lệ trích đúng tên, số lô, ngày (ghi rõ n); phân bố ba trạng thái; thời gian cold và warm (median, p95; n nhỏ thì p95 xấp xỉ giá trị lớn nhất) kèm máy thử; 3–5 ca lỗi điển hình. Báo số thật, không làm tròn đẹp; không phát biểu độ chính xác toàn hệ thống từ mẫu nhỏ. Chi tiết: `data/eval/mini_e2e/README.md`.

### Kiểm thử chấp nhận P0
Mỗi test ghi ngày, môi trường, git SHA, input, expected, observed, Pass/Fail, ảnh hoặc log, người test. Xong trước 11/12 12:00; TC02–TC04 và TC06 chạy lần đầu tại Cổng 2 (10/12 18:00).

| Test | Kịch bản | Chủ test |
| --- | --- | --- |
| TC01 | Chụp hoặc tải 1–4 ảnh hợp lệ và ảnh lỗi; có loading và thông báo lỗi rõ | Tiên, Kim |
| TC02–TC04 | Khớp chính xác; cùng tên khác lô đã xác minh; 0725 và O725, thiếu mã, mâu thuẫn, nguồn review | Kim, Tiên |
| TC05 | Sửa trường, xác nhận phạm vi, nhập tay; đối sánh lại không chạy OCR dư | Tiên, Kim |
| TC06 | Hồ sơ toàn sản phẩm và hồ sơ có điều kiện đi đúng nhánh | Kim, Tây |
| TC07 | Import hai lần, mã 0001, dòng lỗi, trùng | Tây |
| TC08 | Khách vào admin bị từ chối; khách vẫn quét được | Tây, Tiên |
| TC10 | Research hiển thị đúng snapshot, không bịa số OCR | Hội |
| TC11 | Màn hình 360px, Android (iOS nếu có máy), lỗi mạng, file quá lớn | Tiên, Hội |
| TC12 | OCR cold và warm, lỗi DB, sao lưu và khôi phục | Kim, Tây |

TC09 (audit) hoãn cùng FR17.

## 7. Điểm chưa chắc (đừng coi là sự thật)

1. Ngày vòng loại và chung kết: thể lệ khác đặc tả cũ; chờ BTC.
2. Chữ ký `extract_images`, `decide`, `load_recall_dataset` là đề xuất; chưa đối chiếu code.
3. Schema CSV chưa ghi lại; tên cột và định danh nguồn ổn định chưa xác minh.
4. Python 3.14 với RapidOCR và ONNX Runtime chưa smoke test.
5. Điều 6 thể lệ yêu cầu sản phẩm chưa từng đạt giải cấp tương đương trở lên: nhóm tự xác nhận cho báo cáo DSC đã nộp.
