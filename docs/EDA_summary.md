# Kết quả Data Preprocessing & EDA — RecallLens

**Snapshot:** 06/12/2026. Phân tích chạy từ hai CSV v0.4 và ZIP ViFoodLabel V2 nhóm cung cấp. Không dùng ExpDate, không train hoặc chạy OCR. Đây là kết quả phân tích dữ liệu, không phải kết quả phân loại thu hồi.

## A. Recall Database

| Chỉ số | Kết quả |
|---|---:|
| Dòng nguồn theo lô | 238 |
| Dòng bổ trợ | 48 |
| Đủ điều kiện đối sánh sơ bộ | 227 |
| Dòng review | 11 |
| Hồ sơ (recall_id) trong tập chính | 8 |
| Tên chuẩn hóa phân biệt (227 dòng) | 173 |
| Mã lô phân biệt (227 dòng) | 95 |
| Dòng có mã lô bắt đầu bằng 0 (227 dòng) | 170 |
| Mã lô gắn nhiều tên (227 dòng) | 30 |
| Tên có nhiều mã lô (227 dòng) | 39 |
| Cặp mã lô Levenshtein=1 trong cùng tên | 27 |
| Cặp mã lô Levenshtein=1 toàn tập mã phân biệt | 171 |
| Nhóm tên + lô có nhiều dòng trong tập sơ bộ | 5 |
| NSX chuẩn hóa (238 dòng) | 220 |
| HSD chuẩn hóa (238 dòng) | 217 |

![Mã lô trùng](../artifacts/figures/recall/11_batch_collision.png)

**Diễn giải:** 170/227 mã bắt đầu bằng 0, do đó không ép kiểu số. Mã `0725` có 19 dòng thuộc 17 chuỗi tên chuẩn hóa; mã lô không phải định danh toàn cục. 39 tên có nhiều mã lô và 27 cặp cùng tên khác một thao tác ký tự. Đây là lý do thiết kế M0 (tên), M1 (tên + lô), M2 (ứng viên gần + xác minh), không phải bằng chứng M2 đã tốt hơn. Ví dụ `austrogel` có `07125`, `07225`, `07325` cùng có trong database: fuzzy không được tự chọn một lô. 5 nhóm tên–lô lặp cần xem quy cách/ngày/hồ sơ để phân biệt; không coi mọi dòng là một lô duy nhất và không tự gộp. 11 dòng đã bị loại khỏi tập sạch sơ bộ nhưng giữ toàn bộ nguồn. Thiếu NSX/HSD không tự loại hồ sơ theo lô nếu không có điều kiện ngày bắt buộc.

![Phân bố hồ sơ](../artifacts/figures/recall/02_recall_events.png)

165/238 dòng (69,3%) thuộc hồ sơ Vinpharma. Phân bố theo thời gian, nhà sản xuất, nhóm sản phẩm, nguyên nhân phản ánh cách thu thập, không đại diện tình hình toàn quốc. Bảng bổ sung 47 ALL_BATCHES và 1 CONDITIONAL tách khỏi thí nghiệm chính.

## B. ViFoodLabel V2

| Chỉ số | Kết quả |
|---|---:|
| Cặp ảnh–JSON hợp lệ | 600/600 |
| Có nhãn tên sản phẩm | 362/600 |
| Tên chuẩn hóa phân biệt | 321 |
| Nhãn NSX chuẩn hóa được | 94/600 |
| Nhãn HSD chuẩn hóa được | 89/600 |
| Nhãn số lô riêng | 0/600 |
| Dòng ảnh thuộc nhóm SHA-256 trùng | 30 |

| Trạng thái ngày | NSX | HSD |
|---|---:|---:|
| AVAILABLE | 94 | 89 |
| REFERENCE_ONLY | 206 | 235 |
| RELATIVE_DURATION | 93 | 86 |
| REVIEW_UNPARSED | 14 | 7 |
| INVALID_DATE | 0 | 0 |
| MISSING | 193 | 183 |

![Phân bố trạng thái ngày](../artifacts/figures/vifoodlabel/02_date_states.png)

**Diễn giải:** Có cột ngày không đồng nghĩa có giá trị ngày. Ví dụ mẫu 0001 chỉ dẫn xem PRODUCTION CODE/BEST BEFORE. Không điền ngày hiện tại, không suy ra ngày từ thời hạn tương đối, không gán nhãn số lô từ chuỗi mã sau ngày nếu chưa kiểm tra. Năm 2 chữ số quy ước 20xx, ngày liền và nhãn mơ hồ đưa vào review. Số liệu 94/89 là kết quả bộ quy tắc bảo thủ, không phải xác nhận độc lập ngày nhìn thấy trên ảnh. Có 238 nhãn tên thiếu, nên không tính chúng như tên OCR sai khi chưa có ground truth. 30 ảnh byte trùng phải gom khi tách tập. Không suy ra 600 ảnh tương ứng 600 sản phẩm. Chỉ số Laplacian và độ sáng tính trên ảnh grayscale cạnh dài tối đa 1024; không có ngưỡng chất lượng tối ưu, không khẳng định có chữ in chìm. Danh sách 30 ứng viên Laplacian thấp hỗ trợ xem thủ công.

## C. Hệ quả cho phương pháp và Web Demo

- Giữ mã gốc và khóa chuẩn hóa bảo thủ; tìm ứng viên theo tên + mã. Khi có nhiều ứng viên hoặc khác ký tự, yêu cầu xác minh; không thay O/0, I/1 tự động.
- NSX/HSD bổ trợ hoặc bắt buộc theo nội dung hồ sơ. Không yêu cầu mọi người nhập ngày nếu hồ sơ chỉ dựa số lô.
- UI phải cho chụp thêm hoặc nhập tay; giữ riêng OCR raw và giá trị được bổ sung, không tính thao tác người dùng vào điểm OCR.
- Đánh giá OCR trên nhãn có căn cứ. Chưa có ground truth số lô hoặc nhãn thu hồi của ViFoodLabel. Tập audit chưa được điền. Matching trên chuỗi có căn cứ và lỗi mô phỏng phải tách khỏi ảnh thật.
- Thực nghiệm ảnh mờ, chữ in chìm, cùng tên khác lô và M1/M2 chưa được thực hiện. Cần kiểm thử trước khi tuyên bố đáp ứng đầy đủ yêu cầu thầy.

Các bảng chi tiết và JSON được xuất từ `src/eda.py` vào `artifacts/metrics/`. Không dùng số liệu tưởng tượng. 5 kiểm thử code đã chạy thành công. Tài liệu DRAFT v0.4 giữ nguyên, chỉ README và triển khai phản ánh quyết định hoãn ExpDate.
