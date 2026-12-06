# RecallGuard

**Nhận diện thực phẩm thuộc lô thu hồi thông qua hình ảnh bao bì**

HUIT Data Science Challenge 2026 (DSC) · HUIT SSIIC 2026

> Trạng thái: đã có khung web demo Streamlit chạy với bản tạm (stub) và hợp đồng giao tiếp `src/recallguard/contracts.py`. Chưa có OCR, matching thật hay notebook thực nghiệm. Không có kết quả đánh giá đã chạy.

## 1. Giới thiệu

RecallGuard hướng đến hỗ trợ người tiêu dùng tại Việt Nam kiểm tra thông tin trên bao bì thực phẩm đóng gói có trùng với hồ sơ thu hồi đã công bố hay không. Hệ thống dự kiến sử dụng OCR tiền huấn luyện để trích xuất thông tin, chuẩn hóa và đối sánh tên sản phẩm, số lô cùng những điều kiện cần thiết như ngày sản xuất, hạn sử dụng, quy cách. Khi thông tin chưa rõ, người dùng có thể chụp thêm hoặc nhập tay.

Tài liệu thống nhất: [DRAFT v0.4](docs/DRAFT_RecallGuard_v0.4.docx). Phạm vi hồ sơ Việt Nam được thu thập chọn lọc từ 2024 đến 06/12/2026; không phải danh mục đầy đủ hay cảnh báo thu hồi theo thời gian thực. Thu hồi toàn bộ sản phẩm là chức năng bổ trợ, không gộp vào thực nghiệm đối sánh theo lô chính.

## 2. Dữ liệu

| Nguồn | Vai trò | Trạng thái |
| --- | --- | --- |
| [RecallGuard VN – thu hồi theo lô](data/raw/RecallGuard_VN_recalls_v04.csv) | Tiền xử lý, EDA, cơ sở đối chiếu | Có sẵn: 238 dòng nguồn, 227 đủ điều kiện matching sơ bộ |
| [RecallGuard VN – bổ sung](data/raw/RecallGuard_VN_bo_sung_v04.csv) | Thu hồi toàn bộ sản phẩm hoặc theo điều kiện khác | Có sẵn: 48 dòng |
| [ViFoodLabel V2](https://data.mendeley.com/datasets/v97x4ys84h/2) | Đánh giá OCR và trích xuất thông tin nhãn tiếng Việt | Tải riêng; không có nhãn số lô riêng |
| [ExpDate](https://felizang.github.io/expdate/) | Đánh giá OCR vùng ngày tháng/ký tự in trên bao bì | Tải riêng; ưu tiên Products-Real |
| Recall Benchmark | Đánh giá đối sánh và end-to-end | Nhóm xây dựng từ hồ sơ, mẫu có căn cứ và tình huống tổng hợp ghi rõ |

Nguồn của từng hồ sơ thu hồi được ghi trong CSV (`source_url`, `source_locator`, `source_file`, `source_row` và các trường truy xuất liên quan). Giữ nguyên CSV gốc trong `data/raw/`; lưu kết quả xử lý ở `data/processed/`. Đọc mã lô dưới dạng chuỗi để bảo toàn số 0 ở đầu. Không tự điền mã lô hoặc ngày tháng còn thiếu. Rà soát `matching_eligible` và ghi chú chất lượng trước khi lập benchmark. Các ảnh tải riêng lưu tại `data/external/` (không commit mặc định). Kiểm tra giấy phép và trích dẫn khi sử dụng hoặc công bố dữ liệu. Không cần tự thu thập bộ ảnh mới; ViFoodLabel và ExpDate không được gán nhãn thu hồi tùy ý.

## 3. Pipeline dự kiến

```mermaid
flowchart TD
    A[Hồ sơ thu hồi chính thức Việt Nam] --> B[Làm sạch và chuẩn hóa]
    B --> C[Recall Database]
    B --> D[EDA dữ liệu thu hồi]
    E[Ảnh bao bì] --> F[Tiền xử lý ảnh]
    F --> G[OCR tiền huấn luyện]
    G --> H[Trích xuất thông tin]
    H --> I{Đủ thông tin?}
    I -->|Không| J[Chụp thêm hoặc nhập tay]
    J --> H2[Kiểm tra và chuẩn hóa trường bổ sung]
    I -->|Có| K[Đối sánh thông tin]
    H2 --> K
    C --> K
    K --> L[Quyết định và nguồn đối chiếu]
    L --> M[Web Demo]
```

ViFoodLabel và ExpDate là nguồn đánh giá OCR, không phải nguồn dữ liệu thu hồi. Khi triển khai, đầu vào là ảnh người dùng. Thư viện OCR cụ thể chọn sau khảo sát development; không train/fine-tune ở vòng loại. Công nghệ web do TV4 thống nhất với nhóm (Streamlit hoặc Django).

## 4. Phương pháp và đánh giá dự kiến

| ID | Phương pháp |
| --- | --- |
| M0 | Đối sánh theo tên sản phẩm (baseline) |
| M1 | OCR + đối sánh chính xác tên và số lô |
| M2 | Chuẩn hóa, tìm ứng viên gần đúng, đối sánh đa thuộc tính và xác minh |

Fuzzy Matching chỉ tìm ứng viên cần xác minh, không tự xác nhận hai mã lô gần giống nhau. So sánh M0/M1/M2 trên cùng snapshot và đầu vào OCR. Chia development/test cho benchmark khi cần điều chỉnh quy tắc; không chia cơ sở dữ liệu tra cứu để train.

| Thực nghiệm | Nội dung |
| --- | --- |
| E1 | OCR trước/sau tiền xử lý, CER và Exact Match theo trường |
| E2 | Matching: TP, TN, FP, FN, Precision, Recall, F1, FPR, FNR và coverage |
| E3 | End-to-end: ảnh mờ, chữ in chìm nếu có, cùng tên khác lô, thiếu trường |
| E4 | So sánh tự động và người dùng bổ sung; báo riêng kết quả mô phỏng và thực tế |

Báo riêng mẫu thật và tổng hợp. Chưa đủ căn cứ thì ghi `UNKNOWN` cho nhãn tham chiếu; không tính dữ liệu thiếu như mẫu âm đã xác minh. Khi dự đoán `UNCERTAIN`, báo tỷ lệ chưa kết luận và số lô thu hồi chưa được xác nhận, không loại bỏ mẫu khó để nâng điểm. Không dùng giá trị nhập tay để tính thành tích OCR.

## 5. Web Demo – yêu cầu triển khai

- Giới thiệu, hướng dẫn chụp ảnh và giới hạn dữ liệu.
- Tải ảnh/chụp ảnh nếu hỗ trợ, xem trước và bổ sung ảnh của cùng sản phẩm.
- OCR và hiển thị các trường nhận dạng; cho phép chỉnh sửa tên, mã lô, NSX/HSD, quy cách; giữ nguồn OCR/nhập tay.
- Kiểm tra điều kiện cần thiết, yêu cầu chụp lại hoặc nhập bổ sung khi thiếu, chạy lại đối sánh khi sửa thông tin.
- Hiển thị `MATCHED`, `NOT_MATCHED` hoặc `UNCERTAIN` kèm lý do, hồ sơ, ngày, phạm vi và đường dẫn nguồn. Không coi không tìm thấy là an toàn.
- Tra cứu kho thu hồi và nhánh thu hồi toàn bộ sản phẩm riêng; minh chứng EDA/Evaluation nếu đã có kết quả thực tế.

Chi tiết chức năng và kịch bản kiểm thử xem DRAFT v0.4.

### Chạy web demo

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
pytest                          # kiểm thử hợp đồng và bản tạm
```

### Tích hợp OCR và Matching

App chỉ gọi `src/recallguard/api.py`. API tự dùng bản thật nếu file tồn tại, nếu không dùng `stub.py` và hiện cảnh báo "đang chạy bản tạm":

| File | Người cài | Hàm (chữ ký theo `contracts.py`) |
| --- | --- | --- |
| `src/recallguard/ocr.py` | TV2 | `load_ocr_engine()`, `preprocess_image(image)`, `run_ocr(image, engine=None)`, `extract(ocr)` |
| `src/recallguard/matching.py` | TV3 | `match(method, extraction, recalls_df)` |
| `src/recallguard/data.py` (tùy chọn) | TV2 | `load_recalls()` |

API kiểm tra tên tham số khi nạp; sai chữ ký sẽ báo lỗi ngay thay vì lặng lẽ chạy bản tạm. Kết quả đánh giá xuất vào `artifacts/metrics/` và `artifacts/figures/` sẽ tự hiện ở tab "Đánh giá".

## 6. Cấu trúc repository

```text
RecallLens/
├── app/                   # Web Demo
├── artifacts/
│   ├── figures/           # Biểu đồ EDA và hình ảnh thực nghiệm
│   └── metrics/           # Kết quả đánh giá OCR và Matching
├── data/
│   ├── benchmark/         # Ground Truth, Development/Test
│   ├── external/          # Dataset ViFoodLabel và ExpDate
│   ├── processed/         # Dữ liệu sau tiền xử lý
│   └── raw/               # Dữ liệu thu hồi gốc tại Việt Nam
├── docs/                  # Tài liệu đặc tả và thống nhất đề tài
├── notebooks/             # Data Understanding, Preprocessing, EDA, Experiments
├── reports/               # Nội dung báo cáo và bản nộp cuộc thi
├── src/                   # OCR, Extraction, Matching, Validation, Evaluation
├── tests/                 # Kiểm thử từng module và toàn bộ hệ thống
├── .gitignore             # Quy định các tệp không đưa lên GitHub
├── README.md              # Giới thiệu và hướng dẫn sử dụng dự án
└── requirements.txt       # Danh sách thư viện và phiên bản sử dụng
```

Mỗi thư mục chưa có nội dung chứa `.gitkeep` để được lưu trên GitHub. Mã nguồn nằm trong package `src/recallguard/`; nhóm tự tạo notebook và module khi bắt đầu triển khai.

## 7. Phân công

| Thành viên | Trách nhiệm | Vị trí làm việc chính |
| --- | --- | --- |
| TV1 | Phần I, tổng quan, tổng hợp và review báo cáo | `reports/`, `docs/` |
| TV2 | Rà soát dữ liệu, tiền xử lý, EDA, OCR, trích xuất và đánh giá OCR | `data/`, `notebooks/`, `src/`, `results/` |
| TV3 | Benchmark cùng TV2, M0/M1/M2, xác minh, Evaluation, phân tích lỗi | `data/benchmark/`, `notebooks/`, `src/`, `tests/`, `results/` |
| TV4 | Web Demo, form bổ sung, tích hợp và kiểm thử | `app/`, `tests/` |

## 8. Quy ước làm việc trên GitHub

- `main`: phiên bản đã thống nhất; sử dụng pull request khi tích hợp.
- Branch gợi ý: `feature/report`, `feature/data-ocr`, `feature/matching`, `feature/web`.
- TV2 và TV3 thống nhất schema, benchmark và kiểu dữ liệu trước khi bàn giao; TV3 và TV4 thống nhất đầu vào/đầu ra của pipeline. Không đổi contract mà không thông báo nhóm.
- `requirements.txt` có dependency của web demo; TV2 bổ sung engine OCR và chốt phiên bản sau khi chọn môi trường.
- Không commit thông tin nhạy cảm, dữ liệu chưa được cấp quyền hoặc kết quả thực nghiệm giả. Ghi rõ phiên bản dữ liệu, cấu hình và nguồn cho từng kết quả.

## 9. Tài liệu tham khảo