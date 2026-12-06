# EDA — Ghi chú phát triển RecallLens

> Ghi chú phát triển có hỗ trợ AI; nhóm cần kiểm tra, chỉnh sửa và xác minh trên dữ liệu thực tế. Không phải báo cáo kết quả chính thức.

## 1. Phạm vi

Đề tài: Nhận diện thực phẩm thuộc lô thu hồi thông qua hình ảnh bao bì. Hai nguồn riêng biệt: CSV thu hồi Việt Nam (snapshot 06/12/2026, chọn lọc 2024–2026) để đối chiếu; ViFoodLabel V2 để khảo sát ảnh và nhãn, đánh giá OCR về sau. Không dùng ExpDate trong giai đoạn hiện tại; không tự huấn luyện OCR. Không ghép ảnh và hồ sơ không có bằng chứng. Không có ground truth số lô/thu hồi trong ViFoodLabel.

| Nguồn | Vị trí | Vai trò |
|---|---|---|
| Recall Database v0.4, 238 dòng nguồn | `data/raw/RecallGuard_VN_recalls_v04.csv` | Tập chính |
| 48 dòng bổ sung | `data/raw/RecallGuard_VN_bo_sung_v04.csv` | Ngoài thực nghiệm theo lô |
| [ViFoodLabel V2](https://data.mendeley.com/datasets/v97x4ys84h/2), DOI 10.17632/v97x4ys84h.2 | `data/external/ViFoodLabel_V2.zip` | Ảnh và nhãn JSON; tải riêng |

CSV nguồn có `source_url`, `secondary_source_url`, `source_locator`, `source_file`, `source_row`. ViFoodLabel theo công bố CC BY-NC 4.0: ghi công, nêu thay đổi nếu phân phối dữ liệu dẫn xuất, sử dụng phi thương mại; kiểm tra quyền liên quan đến hình ảnh. Không commit ảnh/ZIP lên GitHub. Các CSV giữ nguyên byte từ v0.4. Số dòng không phải số lô duy nhất, mẫu không đại diện toàn quốc.

## 2. Tổ chức code và luồng chạy

```mermaid
flowchart TD
    A[CSV nguồn] --> B[Preprocessing Recall]
    C[Ảnh và JSON ViFoodLabel] --> D[Preprocessing ViFoodLabel]
    B --> E[All / Clean / Review / Supplement]
    D --> F[Manifest và mẫu audit]
    E --> G[Recall EDA]
    F --> H[ViFoodLabel EDA]
    G --> I[Figures và Metrics]
    H --> I
    I -. căn cứ thiết kế .-> J[OCR và Entity Matching ở giai đoạn sau]
```

| File | Chức năng |
|---|---|
| `src/run_data.py` | Điều phối tiền xử lý rồi EDA |
| `src/run_preprocessing.py` | Tạo dữ liệu xử lý, không vẽ EDA |
| `src/run_eda.py` | Chỉ đọc dữ liệu đã xử lý, tạo thống kê/biểu đồ |
| `src/preprocessing/recall_preprocessing.py` | Chuẩn hóa nguồn và cờ review |
| `src/preprocessing/vifoodlabel_preprocessing.py` | Ghép ảnh/JSON, kiểm tra nhãn và chỉ số ảnh |
| `src/preprocessing/image_preprocessing.py` | Ảnh gốc, gray resize, CLAHE, threshold để thử OCR về sau |
| `src/eda/recall_eda.py` | Phân tích bảng thu hồi |
| `src/eda/vifoodlabel_eda.py` | Phân tích ảnh/nhãn |
| `src/eda/visualization.py` | Hàm chung vẽ biểu đồ và phân tích |
| `src/utils/data_utils.py` | CSV dạng chuỗi, chuẩn hóa, Levenshtein |

Notebook 01 khảo sát dữ liệu gốc, 02 tiền xử lý cả hai nguồn, 03 EDA cả hai nguồn. Notebook gọi module để dùng chung logic CLI. Không có `__init__.py`. App/modeling/evaluation chưa triển khai.

Chạy từ gốc repository; có thể dùng `--dataset recall`, `--dataset vifoodlabel` hoặc `--dataset all`. Nếu tên ZIP khác, hỗ trợ `python -m src.run_preprocessing --dataset vifoodlabel --vifood-source "đường/dẫn.zip"` hoặc thư mục giải nén (tên chứa ViFoodLabel để tự nhận diện trong notebook). Chạy EDA sau tiền xử lý. Không cần GPU. Kết quả được tạo trên máy, không đính kèm bản bàn giao. Notebook chưa có output.

## 3. Quy tắc tiền xử lý

- CSV dùng UTF-8 BOM, đọc `dtype=str, keep_default_na=False`. Giữ mọi cột nguồn; `product_key` NFC/trim/casefold, giữ dấu tiếng Việt; `batch_key` giữ số 0 đầu, dấu, hoa/thường; `batch_candidate_key` chỉ tìm ứng viên.
- Ngày giữ nguyên chuỗi nguồn và chuẩn hóa riêng. Không impute tên, mã lô, NSX/HSD. Dòng cần review không phải mẫu âm. Tập clean chỉ đủ điều kiện đối sánh sơ bộ.
- ViFoodLabel ghép stem ảnh/JSON, kiểm tra cú pháp và ảnh, EXIF orientation, SHA-256; trường ngày phân biệt AVAILABLE / REFERENCE_ONLY / RELATIVE_DURATION / REVIEW_UNPARSED / INVALID_DATE / MISSING. Quy tắc DMY/YMD, năm 2 chữ số giả định 20xx; mã liền không tự suy ra ngày. Không có nhãn mã lô thì giữ NOT_ANNOTATED/NOT_ASSESSED. Mẫu audit chưa phải ground truth và không ghi đè bản đã điền.
- Độ sáng, tương phản, Laplacian trên grayscale resize cạnh dài ≤1024 chỉ là proxy. Các biến thể ảnh là ứng viên, chưa chọn tối ưu.

## 4. Nội dung EDA theo Data Mining

| Nhóm phân tích | Recall | ViFoodLabel |
|---|---|---|
| Tổng quan, thống kê mô tả | Cỡ mẫu, nguồn, trường đầy đủ, cờ chất lượng, describe | Cặp ảnh/nhãn, schema, độ đầy đủ, describe |
| Đơn biến | Hồ sơ, nhóm sản phẩm, nhà sản xuất, dạng/độ dài mã lô, khoảng NSX–HSD | Trạng thái ngày, hướng ảnh, kích thước, độ sáng, tương phản, Laplacian |
| Hai biến số | Độ dài mã × số tên dùng chung mã; khoảng NSX–thông báo × NSX–HSD | Độ sáng × tương phản; megapixel × Laplacian; tương phản × Laplacian |
| Hai biến phân loại | Nhóm SP × kiểu mã; nhà SX × hình thức thu hồi | Trạng thái NSX × HSD; hướng ảnh × nhãn tên hiện diện |
| Số theo nhóm | Khoảng NSX–HSD theo nhóm SP | Laplacian theo hướng ảnh |
| Đa biến | Pearson/Spearman trên đặc trưng số dẫn xuất | Pearson/Spearman trên đặc trưng ảnh |
| Ngoại lệ | Boxplot, IQR, ngày mâu thuẫn, hàng review | Boxplot, IQR, ảnh ít sắc nét, ngày cần xác minh |
| Đặc thù | Mã trùng giữa tên, cùng tên nhiều mã, Levenshtein=1 | Nhóm hash trùng, nhãn thiếu, khả năng xây dựng benchmark |

### 4.1. Tương quan và liên hệ

Pearson đo quan hệ tuyến tính; Spearman đo quan hệ đơn điệu dựa trên thứ hạng. Dùng quan sát hợp lệ theo từng cặp, tối thiểu 3; biến hằng/thiếu dữ liệu cho NA. Ma trận `correlation_*_pair_counts.csv` báo mẫu số. Không đưa mã lô dạng số, ID, mã vạch hay mã hóa số tùy ý của tên vào tương quan. Width, height, megapixel, aspect ratio có phụ thuộc toán học; số tên dùng chung mã và số lô theo tên là đặc trưng dẫn xuất, có lặp giữa các dòng. Không suy ra quan hệ nhân quả hoặc khả năng OCR từ tương quan.

Phân tích biến phân loại bằng crosstab số dòng, tỷ lệ theo hàng, heatmap và stacked bar. CSV giữ bảng đầy đủ, biểu đồ giới hạn 10 nhóm phổ biến mỗi trục và gộp còn lại. Cramér's V mô tả độ liên hệ trên cặp không thiếu; kèm tỷ lệ ô tần suất kỳ vọng <5 để lưu ý độ thưa. Không chạy kiểm định suy rộng vì mẫu chọn lọc, dòng cùng hồ sơ có phụ thuộc; V không phải xác suất hay độ chính xác. Nhóm nhỏ/ô thưa cần diễn giải thận trọng.

### 4.2. Ngoại lệ

IQR: Q1−1.5×IQR và Q3+1.5×IQR, chỉ áp dụng với ≥4 quan sát và IQR dương. Không xóa tự động; nếu IQR bằng 0 hoặc không đủ mẫu, ghi trạng thái không áp dụng. Giá trị ngoài ngưỡng là ứng viên rà soát, có thể hợp lệ. Không coi ảnh có Laplacian thấp là chữ in chìm.

## 5. Đầu ra

`data/processed/` chứa `recall_batch_all.csv`, `recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv`, `vifoodlabel_manifest.csv`. `data/benchmark/vifoodlabel_audit_template.csv` là mẫu audit. `artifacts/figures/{recall,vifoodlabel}/` chứa PNG; `artifacts/metrics/{recall,vifoodlabel}/` chứa CSV/JSON: summary, thống kê mô tả, tương quan và số cặp, crosstab, association, IQR bounds/candidates, scatter stats, batch collisions và date review. Chạy CLI hay notebook đều sinh cùng định dạng.

## 6. Diễn giải và bàn giao

Kết quả tham chiếu lần chạy trước: 227 dòng đủ điều kiện sơ bộ, 11 dòng review; 30 mã lô dùng chung giữa các tên, 27 cặp gần cùng tên, 170 dòng có số 0 đầu. ViFoodLabel 362/600 nhãn tên, 94 NSX và 89 HSD chuẩn hóa được, 30 dòng thuộc nhóm hash trùng. Cần đối chiếu lại khi chạy trên máy; không coi là kết quả của phân tích tương quan mới. Bản mở rộng chưa đo OCR hay matching.

- TV2: chạy tiền xử lý/EDA, kiểm tra nguồn, phân tích phát hiện, xác minh nhãn số lô trên ảnh có sẵn, chọn OCR sau thực nghiệm.
- TV3: dùng bảng clean, xem cờ review, thiết kế benchmark và so sánh M0 tên, M1 tên + mã chính xác, M2 xử lý lỗi ký tự + xác minh; fuzzy chỉ tìm ứng viên.
- TV4: app có thể yêu cầu chụp lại/nhập tay khi thiếu thông tin. TV1 tổng hợp kết quả thực tế.

Không dùng EDA như bằng chứng Precision/Recall/FPR/FNR, CER hay độ an toàn thực phẩm. Không tự suy diễn tình trạng hiện hành của hồ sơ. Hạn chế: tập thu hồi thiên về một số vụ, ảnh có mã lô/chữ in chìm và mẫu dương thực tế chưa đủ xác minh; phải báo cáo riêng ca tổng hợp và ảnh thật.
