# REQUIREMENTS — SRS rút gọn RecallLens v1

Chủ tài liệu: Hội (TV1). Ngày: 10/12/2026. Task: T1.01.
Mốc code đối chiếu: `cdd7cca6722e1280126dcf18c28f9bbc791f9a23`.
Tài liệu mô tả yêu cầu P0 và cách nghiệm thu, không xác nhận tất cả chức năng đã triển khai.

## 1. Mục đích và nguồn

RecallLens hỗ trợ người dùng đối chiếu thông tin bao bì thực phẩm với hồ sơ
thu hồi đã thu thập tại Việt Nam. Người dùng chụp/chọn ảnh hoặc nhập tay, xem
và xác nhận thông tin, nhận kết quả có lý do và nguồn văn bản để kiểm tra lại.
Kết quả chỉ có ý nghĩa trong phạm vi dữ liệu và điều kiện của văn bản nguồn.

Nguồn yêu cầu:

- [SPEC_SEED.md](SPEC_SEED.md), mục 1–6: phạm vi, FR/NFR, Use Case, thông điệp và kiểm chứng.
- [AGENTS.md](../AGENTS.md), mục 2: quy tắc bất biến; mục 3, 6–9: phân công và nghiệm thu.
- [APP_INTEGRATION.md](APP_INTEGRATION.md) v0.3: hợp đồng engine–app, R1–R6, cờ xác nhận và `EngineError`.
- [DATA_SCHEMA.md](DATA_SCHEMA.md): schema đã xác minh, import, read service, quản trị dữ liệu.
- [PLAN.md](../PLAN.md): task, phụ thuộc, cổng kiểm soát và bằng chứng thực thi.

Phần thể lệ dưới đây truy vết theo **bản tóm tắt trong SPEC_SEED mục 1**;
chưa đối chiếu văn bản thể lệ đầy đủ. Liên hệ giữa FR và tiêu chí là đề xuất
của nhóm, không phải khẳng định BTC yêu cầu đúng từng chức năng.

## 2. Phạm vi và ưu tiên

P0: Django mobile-first, render phía server; OCR trên CPU; DB vận hành SQLite;
luồng ảnh → OCR → xác nhận/sửa → M2 → kết quả, tra cứu thủ công, danh mục,
đăng nhập/quản trị/import và Research đọc dữ liệu nghiên cứu thật.
EV01 bổ sung mini-test đầu-cuối với ảnh thật, không thay thế đánh giá diện rộng.

| Phạm vi | Quyết định |
| --- | --- |
| FR01–FR11, FR14–FR16, FR20–FR22, EV01 | P0 cho vòng loại |
| FR12, FR13: tài khoản người dùng, lịch sử tra cứu | Hoãn sau 12/12/2026 |
| FR17, FR18, FR23, FR24: audit riêng, dashboard vận hành, so sánh tương tác, error analysis | P1, hoãn; tạm dùng `LogEntry` của Django Admin |
| FR19: phản hồi, theo dõi sản phẩm, thông báo thu hồi | P2, không triển khai trong đợt này |
| Native app, Vite/React, FE/BE tách rời, REST API riêng, cloud bắt buộc | Ngoài phạm vi |

Khi trượt cổng, giảm chi tiết nâng cao của FR10 trước, rồi phần tương tác
của FR22. Giữ luồng scanner, tra cứu thủ công, import và đăng nhập admin.

## 3. Tác nhân và quyền

| Tác nhân | Quyền và trách nhiệm |
| --- | --- |
| Khách tra cứu | Không cần tài khoản; quét/nhập tay, xác nhận thông tin, xem kết quả, danh mục và Research; không được sửa dữ liệu vận hành |
| DataAdmin | Đăng nhập; quản lý dữ liệu theo quyền server; xem import/version; thao tác duyệt cần cả quyền đổi hồ sơ và `recalls.approve_recallrecord` |
| Người vận hành được ủy quyền | Chạy CLI import/dry-run và sao lưu/khôi phục; không giả định P0 có trang upload CSV trên web |
| Nhóm nghiên cứu TV1/TV2 | Chuẩn bị nhãn và artifacts có phiên bản; web Research chỉ đọc; TV1 phụ trách nội dung, TV2 phụ trách engine/đánh giá |
| Người đánh giá/BTC | Xem demo, nguồn, bằng chứng và báo cáo; nhóm cung cấp mã nguồn/dữ liệu được phép chia sẻ khi cần |

## 4. Use Case

| Mã | Tác nhân, tiền điều kiện | Luồng chính và kết quả | Ngoại lệ / ràng buộc |
| --- | --- | --- | --- |
| UC01 — Nhận diện từ ảnh | Khách; có 1–4 ảnh của cùng sản phẩm | Chụp/chọn → preview/xóa/chụp lại → server kiểm ảnh → OCR → hiện raw và trường trích xuất → người dùng sửa/xác nhận → M2 → kết quả có nguồn | Ảnh hỏng/quá giới hạn bị từ chối; có loading và lỗi rõ; có thể bổ sung ảnh hoặc chuyển nhập tay; lỗi kỹ thuật không trở thành decision |
| UC02 — Tra cứu thủ công | Khách; không cần OCR | Nhập tên, lô và thông tin bổ sung → xác nhận trường/phạm vi → `decide(..., input_source="MANUAL")` → cùng định dạng kết quả UC01 | Không tự bật cờ xác nhận; thiếu trường/mã gần giống theo nhánh M2; không gọi OCR khi chỉ đối sánh lại dữ liệu đã nhập |
| UC03 — Xem danh mục | Khách | Tìm/lọc tên, lô, nguồn → phân trang → chi tiết hồ sơ và văn bản nguồn | Không có kết quả tìm kiếm không phải decision `NOT_MATCHED`; danh sách/chi tiết/số đếm dùng cùng R5; ID không tồn tại xử lý rõ |
| UC04 — Đăng nhập/đăng xuất admin | Người được cấp tài khoản quản trị | Xác thực → truy cập chức năng đúng quyền → đăng xuất | Khách bị chuyển tới đăng nhập; người không đủ quyền không được thực hiện thao tác; tra cứu công khai vẫn dùng được |
| UC05 — Import hồ sơ | Người vận hành; ba CSV đúng tên/schema; DB riêng đã migrate | Sao lưu → dry-run xem số đọc/hợp lệ/lỗi → quyết định import thật → upsert bằng `record_id` → lưu `ImportRun` và version | Lỗi nghiêm trọng rollback cả lần; lỗi mềm bỏ dòng và ghi lý do; import lại cùng dữ liệu không tăng số dòng/version; không tự đổi nhóm |
| UC06 — Quản lý/duyệt hồ sơ | DataAdmin; quyền phù hợp | Thêm/sửa/vô hiệu hóa; duyệt review theo checklist nghiệp vụ → tính lại cột dẫn xuất → ghi cùng transaction và tăng version khi thay đổi | Không đổi thẳng review sang clean bằng form; thiếu bằng chứng, rejected hoặc scope không phù hợp thì không duyệt; ưu tiên vô hiệu hóa để giữ truy vết |
| UC07 — Xem Research | Khách/nhóm đánh giá | Xem Data Overview, Data Quality, EDA và Evaluation; đọc số, đơn vị, nguồn và phạm vi đo | Thiếu/hỏng artifacts hiện “chưa có dữ liệu” kèm lý do; không tạo số thay thế, không tính lại đánh giá trong request |

## 5. Yêu cầu chức năng P0

| ID | Yêu cầu và tiêu chí chấp nhận | Chủ / test |
| --- | --- | --- |
| FR01 | Trang chủ có hướng dẫn, phạm vi dữ liệu, nguồn; bố cục dùng được ở 360px | TV4; TC11 |
| FR02 | Chụp camera sau khi thiết bị hỗ trợ hoặc chọn file; preview, xóa, chụp lại; 1–4 ảnh cùng sản phẩm, mỗi ảnh ≤10 MB | TV4; TC01, TC11 |
| FR03 | Gọi OCR thật trên server, có loading và lỗi rõ; hỗ trợ chuyển nhập tay; mock chỉ theo cấu hình và có nhãn “DỮ LIỆU MÔ PHỎNG” | TV2/TV4; TC01, TC12 |
| FR04 | Trích xuất tên, lô, NSX, HSD, quy cách, nhà sản xuất; giữ raw, trạng thái và ứng viên; mã lô là chuỗi | TV2; TC01–TC04 |
| FR05 | Hiển thị thông tin để người dùng sửa/xác nhận; ba cờ chỉ từ thao tác người dùng, không suy từ corrections; hỗ trợ bổ sung ảnh | TV4/TV2; TC05 |
| FR06 | Dùng M2 với adapter DB, đúng R1–R6 và scope; review/CONDITIONAL không được làm căn cứ `MATCHED`; engine cache matcher theo version | TV2/TV3; TC02–TC04, TC06 |
| FR07 | Decision chỉ có `MATCHED`, `NOT_MATCHED`, `UNCERTAIN`; hiển thị lý do, ứng viên và thông tin cần kiểm tra; lỗi kỹ thuật là luồng riêng | TV2/TV4; TC02–TC06, TC12 |
| FR08 | Mọi kết quả có nguồn, số văn bản nếu nguồn cung cấp, phạm vi/điều kiện, ngày hoặc phiên bản thật và thông điệp mục 7 | TV4; TC02–TC06 |
| FR09 | Nhập tay theo tên/lô, dùng cùng M2 và hợp đồng đầu ra; đối sánh lại không chạy OCR dư | TV4/TV2; TC05 |
| FR10 | Tìm/lọc theo tên, lô, nguồn; phân trang và xem chi tiết; tập hiển thị thống nhất với read service R5 | TV3/TV4; kiểm thử read service, TC11 |
| FR11 | Đăng nhập/đăng xuất admin; khách không cần đăng nhập để tra cứu; kiểm quyền phía server | TV3; TC08 |
| FR14 | Django Admin quản lý Product, RecallNotice, RecallRecord theo quyền; ImportRun/DatasetState chỉ đọc trong Admin | TV3; TC08, kiểm thử admin |
| FR15 | Import clean/review/supplement có dry-run, kiểm 62 cột, báo lỗi, giữ số 0 đầu, chống trùng, transaction và nhật ký; không tự chuyển nhóm | TV3; TC07, fixture T1.03 |
| FR16 | Dùng `review_status`/`is_active` cho bản rút gọn; duyệt review sang clean phải đủ checklist DATA_SCHEMA mục 6; đổi dữ liệu phải tính lại R1 và bump version atomic | TV3; TC07–TC08, kiểm thử admin |
| FR20 | Overview/Quality thể hiện đúng snapshot, số lượng và nguồn; số dòng snapshot đọc từ CSV thật theo T1.04; mô tả tiền xử lý có nguồn | TV1; TC10 |
| FR21 | EDA kho thu hồi, ảnh và nhãn đọc figures/metrics thật; hình có tiêu đề, đơn vị và nguồn; thiếu thì báo thiếu | TV1; TC10 |
| FR22 | Bảng M0–M2 từ artifacts: TP, FP, TN, FN, AP, AN, Precision, Recall, F1, FPR, FNR, Coverage; giữ định nghĩa và chú thích E2/E4 của nguồn; không tự suy diễn số OCR/end-to-end | TV1; TC10 |
| EV01 | 20–30 ảnh bao bì thật, ≥5 inkjet/embossed, ≥3 blur/tilt; Hội gán nhãn, Tiên kiểm lại 10 ảnh; Kim đo và lưu `e2e_mini_v1` có n, cấu hình và phiên bản | TV1/TV2/TV4; T1.05, T2.08 |

Các test TC ở bảng trên được định nghĩa trong SPEC_SEED mục 6; chưa có bằng
chứng thực thi thì không được coi là pass. FR16 không bổ sung enum “draft” mới:
giá trị hiện tại là `not_required`, `needs_review`, `approved`, `rejected`.

## 6. Yêu cầu phi chức năng

| ID | Yêu cầu có thể kiểm chứng |
| --- | --- |
| NFR01 | Thử 360px, tablet, desktop; không tràn ngang; trạng thái có chữ/biểu tượng, không chỉ màu |
| NFR02 | Đo OCR cold/warm trên CPU, ghi máy thử, số mẫu, median/p95; không cam kết thời gian chưa đo |
| NFR03 | Thử Chrome Android, Chrome/Edge desktop; Safari iOS nếu có thiết bị; camera có chọn file dự phòng; ghi rõ trình duyệt chưa thử |
| NFR04 | Không suy diễn mã lô/ngày; không đổi O/0, I/1; fuzzy chỉ tạo candidates; tuân thủ quyết định mục 7 |
| NFR05 | CSRF cho mọi POST, kiểm quyền server, secrets từ env; `DEBUG=False` khi demo; không mở runserver ra Internet |
| NFR06 | Kiểm loại và nội dung ảnh phía server; giới hạn số/lượng ảnh; xóa ảnh tạm sau xử lý hoặc TTL; không log ảnh hay thông tin cá nhân |
| NFR07 | Mã lô luôn `str`/CharField; CSV đọc `dtype=str`, `keep_default_na=False`; import giữ nguồn, định danh, version và tính atomic |
| NFR08 | Django modular monolith; app gọi engine qua `scanner/engine_client.py`; không sao chép DSC hoặc import Django vào `src/`; sửa đúng phạm vi vai và có review |
| NFR09 | OCR lỗi, DB rỗng/hỏng, artifacts engine thiếu có lỗi kỹ thuật riêng; lỗi mạng có thông báo/thử lại, không biến thành decision; Research thiếu artifacts vẫn 200 và báo thiếu |
| NFR10 | Không ghi đè snapshot 06/12/2026 hoặc artifacts DSC; đầu ra mới có hậu tố phiên bản; ghi code/model/dataset version và lệnh tái chạy |
| NFR11 | Ghi nguồn pretrained model, hồ sơ, ViFoodLabel V2 CC BY-NC 4.0; không commit ZIP dataset/ảnh riêng tư; công bố dữ liệu và cách dùng AI trung thực |
| NFR12 | Quy trình vận hành có sao lưu trước import/migration và thử khôi phục; demo điện thoại thật qua LAN/hotspot; có phương án laptop offline với thư viện/model đã chuẩn bị |

Giới hạn mặc định 4 ảnh × 10 MB và cấu hình TTL theo hợp đồng/cấu hình; không
hardcode đường dẫn máy. Mục tiêu hiệu năng và hỗ trợ trình duyệt phải có bằng
chứng máy thật, không suy từ unit test. Sao lưu là yêu cầu quy trình, không
khẳng định mọi lệnh import/migrate hiện tự động sao lưu.

## 7. Hợp đồng dữ liệu, quyết định và thông điệp

- Mỗi bản ghi adapter có đúng 62 khóa CSV, mọi giá trị `str`, thiếu là `""`;
  không xuất ID Django trong dict cho engine. `record_id` nguồn là khóa upsert.
- Giữ nguyên `*_key`, `*_norm` từ CSV; sửa/thêm dùng normalization của repo.
- Clean/supplement chỉ active; review gồm mọi dòng chưa rejected, kể cả inactive.
- Version DB `<snapshot_label>#<số nguyên>` đổi cùng transaction thành công;
  import không đổi hoặc rollback không tăng version. Cache không công bố dữ liệu chưa commit.
- `identity_verified`, `batch_verified`, `scope_verified` chỉ lấy từ confirmations;
  thiếu hoặc không phải bool `True` coi là False. UI không mặc định chọn sẵn.

| Tình huống | Kết quả yêu cầu |
| --- | --- |
| Khớp chính xác clean theo tên/lô, không xung đột thuộc tính, đủ xác nhận và phạm vi | `MATCHED` |
| Đúng một hồ sơ `ALL_BATCHES` không thuộc review, đủ xác nhận tên/phạm vi | `MATCHED` theo nhánh toàn sản phẩm; không đòi lô nếu nguồn không có |
| Không có khớp theo nhánh M2 và đã đủ xác minh, không có điều kiện buộc xác minh thêm | `NOT_MATCHED`, chỉ trong snapshot |
| Mã gần giống, thiếu/mâu thuẫn thông tin, nhiều hồ sơ, chưa đủ xác nhận | `UNCERTAIN`, kèm lý do/candidates khi có |
| Evidence khớp thuộc review, kể cả `ALL_BATCHES` và đủ ba cờ | `UNCERTAIN SOURCE_REVIEW_REQUIRED`; wrapper chặn sau matcher |
| Hồ sơ `CONDITIONAL` | `UNCERTAIN`, yêu cầu xác minh điều kiện |
| Dataset rỗng/sai hợp đồng/không đọc được, OCR hoặc ảnh lỗi, thiếu tài nguyên engine | `EngineError` theo APP_INTEGRATION mục 6; không trả một trong ba decision |

Nhãn: `MATCHED` — “Khớp hồ sơ thu hồi”; `NOT_MATCHED` — “Chưa thấy trong dữ
liệu đã thu thập”; `UNCERTAIN` — “Cần xác minh”. Ánh xạ UI tập trung ở
`app/scanner/messages.py`. Mọi trang kết quả phải hiển thị nguyên thông điệp:

> Đối chiếu với dữ liệu thu hồi đã thu thập đến [ngày/phiên bản]. Kết quả chưa tìm thấy không xác nhận sản phẩm an toàn hoặc không thuộc thông báo mới. Vui lòng kiểm tra nguồn chính thức khi cần.

Thay placeholder bằng ngày/phiên bản dữ liệu thật đang dùng; không gắn ngày
hiện tại để giả thành dữ liệu mới. Không dùng từ ngữ khẳng định vượt phạm vi này.

## 8. Ma trận FR ↔ thể lệ ↔ năm nhóm tiêu chí Điều 8

Theo SPEC_SEED mục 1: C1 = phân tích bài toán/tính cấp thiết; C2 = Smart và
Innovation; C3 = kỹ thuật/mức độ hoàn thiện; C4 = khả thi/giá trị ứng dụng/hướng
phát triển; C5 = báo cáo/thuyết trình/demo/vấn đáp. Thang tổng 100; chưa có
trọng số chi tiết, không tự chia điểm. “●” biểu thị nhóm dự kiến dùng bằng chứng
để trình bày, không phải điểm đã đạt hoặc xác nhận tính mới.

| FR / bằng chứng dự kiến | Điều liên quan theo bản tóm tắt | C1 | C2 | C3 | C4 | C5 |
| --- | --- | --- | --- | --- | --- | --- |
| FR01: vấn đề, đối tượng dùng, hướng dẫn/phạm vi | Điều 8 | ● | — | ● | ● | ● |
| FR02–FR05: demo OCR và người dùng xác nhận, không tự suy diễn | Điều 8 | ● | ● | ● | ● | ● |
| FR06–FR08: M2, trạng thái bất định, nguồn và giới hạn quyết định | Điều 8; Điều 2.4 về trung thực | ● | ● | ● | ● | ● |
| FR09–FR10: nhập tay/danh mục, dùng được khi không có ảnh | Điều 8 | ● | — | ● | ● | ● |
| FR11, FR14: xác thực và phân quyền quản trị | Điều 8 | — | — | ● | ● | ● |
| FR15–FR16: kiểm chứng import, truy vết, kiểm duyệt dữ liệu | Điều 8; Điều 2.4 về nguồn dữ liệu | — | — | ● | ● | ● |
| FR20: nguồn, chất lượng dữ liệu và phạm vi snapshot | Điều 8; Điều 2.4 | ● | — | ● | ● | ● |
| FR21: EDA có nguồn, đơn vị và giới hạn mẫu | Điều 8; Điều 2.4 | ● | ● | ● | — | ● |
| FR22: M0–M2 từ artifacts, định nghĩa chỉ số, giới hạn đánh giá | Điều 8; Điều 2.4 | — | ● | ● | ● | ● |
| EV01: số đo đầu-cuối, thời gian, ca lỗi và giới hạn mẫu nhỏ | Điều 8; Điều 2.4 | — | ● | ● | ● | ● |

Điều 5 (đăng ký) và Điều 6 (điều kiện dự thi) là trách nhiệm của nhóm,
không tạo FR phần mềm để thay thế. Nhóm cần tự xác nhận sản phẩm chưa từng
đạt giải cấp tương đương trở lên và tình trạng báo cáo DSC; chưa có bằng chứng
thì ghi “chờ xác nhận”. Theo SPEC_SEED, BTC có quyền kiểm tra code/dữ liệu;
bản tóm tắt chưa chỉ rõ điều khoản cho quyền này nên không tự gán số điều.

## 9. Kiểm chứng, giả định và giới hạn

- Mỗi lần nghiệm thu ghi ngày, môi trường, git SHA, input, expected, observed,
  Pass/Fail và người kiểm. Nhật ký ở PLAN; TC01–TC12 theo SPEC_SEED, TC09 hoãn.
- Nghiệm thu T1.01: lệnh kiểm FR trong PLAN in `[]`, thoát 0. Điều này chỉ chứng
  minh đủ mã FR trong tài liệu; cần reviewer kiểm nội dung và nguồn.
- DoD còn yêu cầu kiểm thử phù hợp, toàn suite pass, chạy từ clone sạch và
  PR có reviewer; không đánh dấu chức năng hoàn thành chỉ vì có SRS.
- Snapshot nguồn: 227 clean, 11 review, 48 supplement (47 toàn sản phẩm,
  1 có điều kiện) theo DATA_SCHEMA; 286 dòng không có nghĩa là 286 lô đủ điều kiện.
- Các số 600 cặp ảnh/nhãn, 2.270 ca benchmark (470 dev + 1.800 test), 16 ảnh
  OCR dev/61 lượt suy luận là thông tin từ SPEC_SEED; không phải phép đo mới
  của tài liệu này và không được diễn giải thành độ chính xác đầu-cuối.
- Mini-test 20–30 ảnh chỉ là yêu cầu EV01; không tuyên bố đã thu thập/đo đủ.
  Ảnh và nhãn riêng tư không đưa vào git; cần hướng dẫn gán nhãn thật trước thực hiện.
- SPEC_SEED còn các ghi chú cũ “chưa có schema/chữ ký/smoke test”. Đối chiếu
  DATA_SCHEMA, APP_INTEGRATION v0.3 và ENV cho phần đã cập nhật; hợp đồng được
  chốt không đồng nghĩa wrapper thật đã có. Main tại SHA trên chưa có
  `src/modeling/app_api.py` và `app/scanner/engine_client.py`; còn cần kiểm thử
  DB → engine thật → trang kết quả/lỗi, kể cả review `ALL_BATCHES`.
- Dự án dự kiến vòng loại 12/12/2026, chung kết 08/01/2027 theo bản tóm tắt
  thể lệ; khác lịch cũ và vẫn chờ BTC xác nhận. Khóa code nội bộ 11/12 21:30.
- ViFoodLabel V2 và pretrained model có điều kiện sử dụng/nguồn riêng; không
  suy ra quyền thương mại hóa từ việc chạy được prototype. Việc công bố cần
  kiểm lại giấy phép và quy định sử dụng AI trong văn bản thể lệ đầy đủ.
