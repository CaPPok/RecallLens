# artifacts/ — Danh mục tệp kết quả

Chủ: Kim (TV2). Bản 1, 10/12/2026 (T2.04). Tài liệu chỉ mô tả, không sửa nội dung tệp nào.

Người đọc chính: Hội (TV1) khi dựng trang Research (T1.02, T1.04, T1.06). App chỉ **đọc** `artifacts/`, không tính lại trong request (AGENTS.md quy tắc 7).

## 0. Quy tắc dùng

- **Không ghi đè** bất kỳ tệp nào dưới đây: đây là artifacts của báo cáo DSC (AGENTS.md quy tắc 8). Lệnh "Cách tạo" ghi vào đúng các đường dẫn này, nên **không chạy lại** chúng trên repo. Kết quả mới phải ghi vào thư mục mới có hậu tố phiên bản, ví dụ `artifacts/metrics/e2e_mini_v1/`. Riêng `run_preprocessing` (và `run_data`) còn ghi đè `data/processed/*`, tức snapshot 06/12/2026.
- Mọi lệnh chạy từ gốc repo, dạng `python -m src.<module>`.
- Đọc CSV bằng `dtype=str`, `keep_default_na=False`. Ô trống là `""`, không phải số 0.
- Snapshot dữ liệu thu hồi là **06/12/2026** (`data/processed/recall_batch_*.csv`, `recall_supplement.csv`): 227 clean, 11 review, 48 supplement. Dữ liệu ảnh là **ViFoodLabel V2** (600 cặp ảnh–nhãn, CC BY-NC 4.0), qua `data/processed/vifoodlabel_manifest.csv`.
- Mọi tệp hiện có đều sinh ngày 06/12/2026 (commit `e639795`, `8b3eb97`, `4583828`).
- Cột "Khóa chính" là tập cột duy nhất trên mỗi dòng. Các khóa này đã được kiểm bằng dữ liệu thật ngày 10/12/2026: không có dòng trùng. Bảng đếm một chiều dùng cột phân loại làm khóa.

### Số nào được phép đưa lên trang Research

| Nhóm | Được dùng | Lưu ý bắt buộc khi hiển thị |
| --- | --- | --- |
| `recall/`, `vifoodlabel/` (EDA) | Có | Thống kê mô tả trên snapshot, không suy diễn nhân quả |
| `matching/` (M0–M2) | Có | Benchmark **văn bản có kiểm soát** sinh từ snapshot, không phải ảnh thật hay người dùng thật (`protocol.json`). `M2_ORACLE_ASSISTED` là mô phỏng |
| `ocr_smoke_10/` | Chỉ để minh họa | Smoke test 10 ảnh (`smoke_only: true`); nhãn là proxy, không phải văn bản nhìn thấy đã kiểm. Không công bố là độ chính xác OCR |
| `ocr/` | **Không** | Lần chạy đầy đủ **chưa hoàn tất**: chỉ có 61 lượt OCR trên 16 ảnh development, không có `predictions.csv` hay `summary.json` |
| Đầu-cuối (ảnh thật → kết quả) | **Chưa có số liệu** | Chờ T2.08 (`e2e_mini_v1`). Trang hiển thị "chưa có số liệu" |

---

## 1. `artifacts/figures/`

Hình PNG, dpi 150. Không có schema, nên cột khóa không áp dụng.

| Tệp | Nội dung |
| --- | --- |
| `.gitkeep` | Tệp rỗng giữ thư mục trong git |

### 1.1 `artifacts/figures/recall/`

- Cách tạo: `python -m src.run_eda --dataset recall` (`src/eda/recall_eda.py`, `src/eda/visualization.py`).
- Snapshot: thu hồi 06/12/2026. "Tập chính" = `recall_batch_all.csv` (238 dòng = clean + review). "Tập sơ bộ" = `recall_batch_clean.csv` (227 dòng).
- Bảng số đi kèm nằm ở `artifacts/metrics/recall/`.

| Tệp | Nội dung |
| --- | --- |
| `01_completeness.png` | Tỷ lệ % có giá trị của 10 trường, tập chính (số liệu: `field_completeness.csv`) |
| `02_recall_events.png` | Số dòng theo hồ sơ thu hồi `recall_id` (`recall_id.csv`) |
| `03_category.png` | Phân bố nhóm sản phẩm (`product_category.csv`) |
| `04_manufacturer.png` | Nhà sản xuất theo dữ liệu công bố, top 12 (`manufacturer.csv`) |
| `05_recall_type.png` | Hình thức thu hồi (`recall_type.csv`) |
| `06_notice_month.png` | Tháng thông báo (`notice_month_norm.csv`) |
| `07_quality.png` | Cờ chất lượng nguồn (`quality_flag.csv`) |
| `08_scope.png` | Phạm vi thu hồi, gộp tập chính và supplement (`recall_scope.csv`) |
| `09_batch_pattern.png` | Định dạng mã lô, tập sơ bộ (`batch_pattern_clean.csv`) |
| `10_batch_length.png` | Độ dài mã lô, tập sơ bộ (`batch_length_clean.csv`) |
| `11_batch_collision.png` | Mã lô trùng giữa nhiều tên sản phẩm, top 15 (`batch_collisions.csv`) |
| `12_multiple_batches.png` | Cùng tên sản phẩm có nhiều mã lô, top 10 (`product_multiple_batches.csv`) |
| `13_shelf_life.png` | Histogram khoảng NSX–HSD (ngày), tập sơ bộ (`shelf_life_days.csv`) |
| `box_shelf_life_by_category.png` | Boxplot khoảng NSX–HSD theo nhóm sản phẩm |
| `correlation_pearson.png` | Heatmap tương quan Pearson của 5 đặc trưng số (`correlation_pearson.csv`) |
| `correlation_spearman.png` | Heatmap tương quan Spearman (`correlation_spearman.csv`) |
| `crosstab_manufacturer_vs_recall_type.png` | Heatmap số dòng nhà sản xuất × hình thức thu hồi |
| `crosstab_product_category_vs_batch_pattern.png` | Heatmap số dòng nhóm sản phẩm × định dạng mã lô |
| `numeric_boxplots.png` | Boxplot các đặc trưng số và ứng viên ngoại lệ IQR (`iqr_bounds.csv`) |
| `scatter_batch_length_products_per_batch.png` | Scatter độ dài mã lô × số sản phẩm dùng chung mã lô |
| `scatter_mfg_to_notice_days_shelf_life_days.png` | Scatter số ngày NSX → thông báo × khoảng NSX–HSD |
| `stacked_manufacturer_vs_recall_type.png` | Cột chồng % theo dòng: nhà sản xuất × hình thức thu hồi |
| `stacked_product_category_vs_batch_pattern.png` | Cột chồng % theo dòng: nhóm sản phẩm × định dạng mã lô |

### 1.2 `artifacts/figures/vifoodlabel/`

- Cách tạo: `python -m src.run_eda --dataset vifoodlabel` (`src/eda/vifoodlabel_eda.py`).
- Snapshot: ViFoodLabel V2, 600 ảnh (`vifoodlabel_manifest.csv`). Đặc trưng ảnh là proxy (độ sáng, tương phản, Laplacian), không phải đánh giá chất lượng thủ công.

| Tệp | Nội dung |
| --- | --- |
| `01_label_completeness.png` | Tỷ lệ % trường nhãn không trống, 9 trường (`label_completeness.csv`) |
| `02_date_states.png` | Trạng thái giá trị NSX và HSD trong nhãn (`date_states.csv`) |
| `03_megapixels.png` | Histogram độ phân giải (megapixel) |
| `04_brightness.png` | Histogram độ sáng trung bình, mức xám 0–255 |
| `05_contrast.png` | Histogram độ lệch chuẩn mức xám (proxy tương phản) |
| `06_sharpness.png` | Histogram phương sai Laplacian (proxy độ nét) |
| `07_orientation.png` | Hướng ảnh sau xử lý EXIF (`orientation.csv`) |
| `box_sharpness_by_orientation.png` | Boxplot độ nét theo hướng ảnh |
| `correlation_pearson.png` | Heatmap tương quan Pearson của 9 đặc trưng ảnh |
| `correlation_spearman.png` | Heatmap tương quan Spearman của 9 đặc trưng ảnh |
| `crosstab_mfg_date_state_vs_expiry_date_state.png` | Heatmap trạng thái NSX × trạng thái HSD |
| `crosstab_orientation_vs_product_name_present.png` | Heatmap hướng ảnh × có nhãn tên sản phẩm |
| `numeric_boxplots.png` | Boxplot 9 đặc trưng ảnh và ứng viên ngoại lệ IQR |
| `scatter_gray_mean_gray_std.png` | Scatter độ sáng × tương phản |
| `scatter_gray_std_laplacian_var.png` | Scatter tương phản × độ nét |
| `scatter_megapixels_laplacian_var.png` | Scatter độ phân giải × độ nét |
| `stacked_mfg_date_state_vs_expiry_date_state.png` | Cột chồng % theo dòng: trạng thái NSX × HSD |
| `stacked_orientation_vs_product_name_present.png` | Cột chồng % theo dòng: hướng ảnh × có tên sản phẩm |

### 1.3 `artifacts/figures/matching/`

- Cách tạo: `python -m src.run_evaluation --task matching` (`src/evaluation/matching_evaluation.py`).
- Snapshot: benchmark `data/benchmark/matching_controlled.csv` sinh từ snapshot thu hồi 06/12/2026.

| Tệp | Nội dung |
| --- | --- |
| `test_metrics.png` | Split `test` (1.800 ca): coverage, `recall_all_positive`, `false_alert_rate_all_negative` của M0, M1, M2, M2_ORACLE_ASSISTED (số liệu: `metrics/matching/summary.csv`) |

### 1.4 `artifacts/figures/ocr_smoke_10/`

- Cách tạo: `python -m src.run_evaluation --task ocr --limit 10` (`src/evaluation/ocr_evaluation.py`). Cần ảnh ViFoodLabel (ZIP hoặc thư mục, `--vifood-source`), không có trong git.
- Snapshot: ViFoodLabel V2, 10 ảnh. Chỉ là smoke test.

| Tệp | Nội dung |
| --- | --- |
| `variant_comparison.png` | So sánh 4 biến thể tiền xử lý ảnh theo split: chứa tên (proxy), khớp tên, NSX, HSD. Tiêu đề hình ghi rõ "not verified full transcription" (số liệu: `metrics/ocr_smoke_10/variant_comparison.csv`) |

---

## 2. `artifacts/metrics/`

| Tệp | Nội dung | Khóa chính |
| --- | --- | --- |
| `.gitkeep` | Tệp rỗng giữ thư mục trong git | — |

### 2.1 `artifacts/metrics/recall/`

- Cách tạo: `python -m src.run_eda --dataset recall`. Snapshot thu hồi 06/12/2026.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `summary.json` | Số tổng: 238 dòng tập chính, 48 supplement, 227 clean, 11 review, 8 hồ sơ thu hồi, 173 tên chuẩn hóa, 95 mã lô, 30 mã lô trùng giữa nhiều tên, 170 dòng clean có số 0 đầu mã lô, `top_collision` (5 mã lô trùng nhiều nhất) | 1 object | — |
| `field_completeness.csv` | Mỗi trường: `available`, `missing`, `available_pct` trên tập chính | 10 | `field` |
| `recall_id.csv` | Số dòng theo hồ sơ thu hồi | 8 | `recall_id` |
| `product_category.csv` | Số dòng theo nhóm sản phẩm | 3 | `product_category` |
| `manufacturer.csv` | Số dòng theo nhà sản xuất | 9 | `manufacturer` |
| `recall_type.csv` | Số dòng theo hình thức thu hồi | 2 | `recall_type` |
| `recall_reason.csv` | Số dòng theo lý do thu hồi | 7 | `recall_reason` |
| `recall_scope.csv` | Số dòng theo phạm vi, gộp tập chính và supplement | 3 | `recall_scope` |
| `notice_month_norm.csv` | Số dòng theo tháng thông báo | 6 | `notice_month_norm` |
| `quality_flag.csv` | Số dòng theo cờ chất lượng nguồn | 8 | `quality_flag` |
| `batch_pattern_clean.csv` | Định dạng mã lô, tập sơ bộ | 3 | `batch_pattern` |
| `batch_length_clean.csv` | Độ dài mã lô, tập sơ bộ | 7 | `length` |
| `batch_collisions.csv` | Mỗi mã lô: số dòng, số tên phân biệt, danh sách tên và `record_id` | 95 | `batch_key` |
| `product_multiple_batches.csv` | Mỗi tên chuẩn hóa: số mã lô phân biệt, danh sách mã lô | 173 | `product_key` |
| `near_batch_pairs_same_product.csv` | Cặp mã lô cách nhau 1 ký tự trong cùng tên sản phẩm | 27 | `product_key`, `batch_a`, `batch_b` |
| `near_batch_pairs_global.csv` | Cặp mã lô cách nhau 1 ký tự trên toàn tập sơ bộ | 171 | `batch_a`, `batch_b` |
| `same_product_batch_review.csv` | Nhóm (tên, mã lô) có nhiều dòng, kèm số giá trị NSX/HSD khác nhau | 5 | `product_key`, `batch_key` |
| `shelf_life_days.csv` | Khoảng NSX–HSD theo hồ sơ (chỉ dòng có đủ hai ngày) | 191 | `record_id` |
| `review_queue.csv` | 11 dòng nhóm review, kèm lý do và ghi chú xác minh | 11 | `record_id` |
| `numeric_features.csv` | 5 đặc trưng số mỗi hồ sơ clean: `batch_length`, `shelf_life_days`, `mfg_to_notice_days`, `products_per_batch`, `batches_per_product` | 227 | `record_id` |
| `descriptive_numeric.csv` | Thống kê mô tả (count, mean, std, min, tứ phân vị, max, missing) của 5 đặc trưng | 5 | `feature` |
| `iqr_bounds.csv` | Ngưỡng IQR và số ứng viên ngoại lệ mỗi đặc trưng | 5 | `feature` |
| `iqr_candidates.csv` | Giá trị nằm ngoài ngưỡng IQR | 49 | `record_id`, `feature` |
| `correlation_pearson.csv` | Ma trận tương quan Pearson 5×5 | 5 | `feature` |
| `correlation_pearson_pair_counts.csv` | Số cặp giá trị đủ để tính từng ô Pearson | 5 | `feature` |
| `correlation_spearman.csv` | Ma trận tương quan Spearman 5×5 | 5 | `feature` |
| `correlation_spearman_pair_counts.csv` | Số cặp giá trị đủ để tính từng ô Spearman | 5 | `feature` |
| `scatter_pair_stats.csv` | n và Pearson r của 2 cặp scatter | 2 | `x`, `y` |
| `crosstab_manufacturer_vs_recall_type.csv` | Bảng chéo số dòng | 9 | `manufacturer` |
| `crosstab_manufacturer_vs_recall_type_row_pct.csv` | Bảng chéo % theo dòng | 9 | `manufacturer` |
| `crosstab_product_category_vs_batch_pattern.csv` | Bảng chéo số dòng | 3 | `product_category` |
| `crosstab_product_category_vs_batch_pattern_row_pct.csv` | Bảng chéo % theo dòng | 3 | `product_category` |
| `association_manufacturer_vs_recall_type.csv` | Cramér's V, tỷ lệ ô kỳ vọng < 5; `interpretation = DESCRIPTIVE_ONLY` | 1 | `variable_a`, `variable_b` |
| `association_product_category_vs_batch_pattern.csv` | Như trên cho nhóm sản phẩm × định dạng mã lô | 1 | `variable_a`, `variable_b` |

### 2.2 `artifacts/metrics/vifoodlabel/`

- Cách tạo: `python -m src.run_eda --dataset vifoodlabel`. Snapshot ViFoodLabel V2, 600 ảnh.
- Lưu ý từ `summary.json`: `batch_labels_available = 0`. Nhãn ViFoodLabel **không có mã lô**, nên không có chỉ số OCR mã lô nào từ tập này.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `summary.json` | 600 mẫu, 600 cặp hợp lệ, 362 có nhãn tên, 321 tên phân biệt, 0 nhãn mã lô, trạng thái NSX/HSD, 30 ảnh nghi trùng, kích thước trung vị 1200×1600 | 1 object | — |
| `label_completeness.csv` | Mỗi trường nhãn: `present`, `missing`, `present_pct` | 9 | `field` |
| `date_states.csv` | Số ảnh theo trạng thái NSX và HSD | 6 | `state` |
| `date_formats.csv` | Định dạng ngày gặp ở giá trị `AVAILABLE` | 10 | `field`, `format` |
| `date_review_queue.csv` | Mẫu có ngày `REVIEW_UNPARSED`/`INVALID_DATE` hoặc sai thứ tự | 14 | `sample_id` |
| `orientation.csv` | Số ảnh theo hướng | 2 | `orientation` |
| `image_dimensions.csv` | Số ảnh theo kích thước | 2 | `width`, `height` |
| `low_sharpness_candidates.csv` | 30 ảnh có Laplacian thấp nhất | 30 | `sample_id` |
| `product_name_groups.csv` | Mỗi tên chuẩn hóa: số mẫu, danh sách `sample_id` | 321 | `product_key` |
| `numeric_features.csv` | 9 đặc trưng ảnh mỗi mẫu | 600 | `sample_id` |
| `descriptive_numeric.csv` | Thống kê mô tả 9 đặc trưng | 9 | `feature` |
| `iqr_bounds.csv` | Ngưỡng IQR mỗi đặc trưng | 9 | `feature` |
| `iqr_candidates.csv` | Giá trị ngoài ngưỡng IQR | 122 | `sample_id`, `feature` |
| `correlation_pearson.csv` | Ma trận Pearson 9×9 | 9 | `feature` |
| `correlation_pearson_pair_counts.csv` | Số cặp đủ để tính từng ô Pearson | 9 | `feature` |
| `correlation_spearman.csv` | Ma trận Spearman 9×9 | 9 | `feature` |
| `correlation_spearman_pair_counts.csv` | Số cặp đủ để tính từng ô Spearman | 9 | `feature` |
| `scatter_pair_stats.csv` | n và Pearson r của 3 cặp scatter | 3 | `x`, `y` |
| `crosstab_mfg_date_state_vs_expiry_date_state.csv` | Bảng chéo số dòng trạng thái NSX × HSD | 5 | `mfg_date_state` |
| `crosstab_mfg_date_state_vs_expiry_date_state_row_pct.csv` | Bảng chéo % theo dòng | 5 | `mfg_date_state` |
| `crosstab_orientation_vs_product_name_present.csv` | Bảng chéo số dòng hướng ảnh × có tên | 2 | `orientation` |
| `crosstab_orientation_vs_product_name_present_row_pct.csv` | Bảng chéo % theo dòng | 2 | `orientation` |
| `association_mfg_date_state_vs_expiry_date_state.csv` | Cramér's V; `DESCRIPTIVE_ONLY` | 1 | `variable_a`, `variable_b` |
| `association_orientation_vs_product_name_present.csv` | Cramér's V; `DESCRIPTIVE_ONLY` | 1 | `variable_a`, `variable_b` |

### 2.3 `artifacts/metrics/matching/`

- Cách tạo: `python -m src.run_evaluation --task matching`. Lệnh dựng lại `data/benchmark/matching_controlled.csv` rồi chạy `RecallMatcher` với M0, M1, M2.
- Snapshot: benchmark 2.270 ca sinh từ snapshot thu hồi 06/12/2026; split theo hash `product_key` (470 development, 1.800 test). Ngưỡng cố định: độ giống tên 0,85; khoảng cách mã lô 1.
- Định nghĩa chỉ số: `src/evaluation/metrics.py`. Ca `UNCERTAIN` là từ chối quyết định (`abstained_*`): bị loại khỏi mẫu số của các chỉ số `*_decided`, nhưng vẫn tính trong `coverage`, `recall_all_positive`, `correct_decision_rate_all`.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `protocol.json` | Nguồn `CONTROLLED_TEXT`, ngưỡng, cách split, số ca, cảnh báo: oracle là mô phỏng, không phải nghiên cứu người dùng | 1 object | — |
| `summary.csv` | TP, FP, TN, FN, AP, AN, coverage, precision, recall, F1, FPR, FNR… theo split × phương pháp (M0, M1, M2, M2_ORACLE_ASSISTED) | 8 | `split`, `method` |
| `by_scenario.csv` | Như `summary.csv`, tách theo 10 kịch bản (`positive_exact`, `negative_confusable_lot`…) | 80 | `split`, `method`, `scenario` |
| `predictions.csv` | Quyết định từng ca × phương pháp: `status`, `reason`, số ứng viên, ứng viên đúng có trong danh sách, `evidence_ids`, `latency_ms` | 9.080 | `case_id`, `method` |
| `errors_and_abstentions.csv` | Tập con của `predictions.csv`: ca dương không `MATCHED` và ca âm không `NOT_MATCHED` | 3.419 | `case_id`, `method` |

### 2.4 `artifacts/metrics/ocr_smoke_10/`

- Cách tạo: `python -m src.run_evaluation --task ocr --limit 10 --vifood-source <ZIP hoặc thư mục ảnh>`.
- Snapshot: ViFoodLabel V2, 10 ảnh (5 development, 5 test). Mô hình PP-OCRv5 mobile Latin (RapidOCR 3.10.0, ONNX Runtime 1.32.0, CPU).
- `summary.json` ghi `smoke_only: true`, `end_to_end_status: NO_VERIFIED_RECALL_LABELS`, `audit_file: null`: chưa có nhãn kiểm tay, nên **không có số mã lô và không có số đầu-cuối**.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `summary.json` | Cấu hình mô hình, phiên bản gói, biến thể được chọn (`original`), kết quả theo split × biến thể, giới hạn | 1 object | — |
| `split.csv` | Mẫu được chọn, nhóm và split, hash ảnh | 10 | `sample_id` |
| `predictions.csv` | Giá trị dự đoán và nhãn proxy/visible 4 trường mỗi lượt OCR, `latency_ms`, lỗi | 25 | `sample_id`, `variant` |
| `ocr_lines.jsonl` | Dòng OCR thô (text, confidence, polygon) và trường trích xuất mỗi lượt; 0 lỗi | 25 dòng JSON | `sample_id`, `variant` |
| `variant_comparison.csv` | Tỷ lệ chứa tên, khớp tên, NSX, HSD, mã lô theo split × biến thể | 5 | `split`, `variant` |

### 2.5 `artifacts/metrics/ocr/`

- Cách tạo: `python -m src.run_evaluation --task ocr --vifood-source <…>` (không `--limit`).
- Trạng thái: **chưa hoàn tất**. Lần chạy dừng ở pha development, sau 61 lượt OCR trên 16 ảnh. Không có `predictions.csv`, `summary.json`, `variant_comparison.csv`. Không dùng làm số liệu.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `split.csv` | Split nhóm của toàn bộ 600 ảnh (141 development, 459 test), hash ảnh | 600 | `sample_id` |
| `ocr_lines.jsonl` | Dòng OCR thô của 61 lượt đã chạy (16 ảnh development, 4 biến thể); 0 lỗi | 61 dòng JSON | `sample_id`, `variant` |

### 2.6 `artifacts/metrics/extraction_app_v1/` (T2.06, 10/12/2026)

- Cách tạo: `python -m src.evaluation.extraction_diff --out artifacts/metrics/extraction_app_v1`. Chỉ đọc `ocr_smoke_10/` và `ocr/` (không chạy lại OCR); script từ chối ghi vào thư mục DSC.
- So `extraction.extract` (DSC, không đổi) với `extraction.extract_app` (đường app) trên 86 lượt OCR đã lưu. Đây là **so sánh hành vi**, không phải độ chính xác (dòng OCR chưa có nhãn đã kiểm). **Không** đưa lên trang Research như số liệu.
- Kết quả: 82 dòng trường khác. 8 trường mới `AVAILABLE` đều là `package_size`/`manufacturer`; không trường số lô hay ngày nào. Nhãn ngày được nhận nhưng giá trị ra `REVIEW_UNPARSED`, `REFERENCE_ONLY` hoặc `RELATIVE_DURATION`; 23 danh sách gợi ý tên đổi.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `extraction_diff.csv` | Mỗi dòng là một trường có `state`/`value`/`candidates` (hoặc gợi ý tên) khác giữa hai hàm | 82 | `source`, `sample_id`, `variant`, `field` |
| `summary.json` | Hai hàm so sánh, số lượt, đếm theo trường × chuyển trạng thái | 1 đối tượng | — |

### 2.7 `artifacts/metrics/equivalence_csv_db_v1/` (T2.07, 11/12/2026)

- Cách tạo: xuất dataset từ DB đã import snapshot, rồi so với adapter CSV:
  `python app/manage.py shell -c "import json; from recalls.repository import load_recall_dataset; open('tmp/db_dataset.json','w',encoding='utf-8').write(json.dumps(load_recall_dataset(), ensure_ascii=False))"`, sau đó
  `python -m src.evaluation.equivalence --db-json tmp/db_dataset.json --out artifacts/metrics/equivalence_csv_db_v1` (thoát mã 1 nếu có sai lệch).
- Hợp đồng mục 8.4: cùng engine (`src/modeling` tại `fcbb437`), cùng bộ ca, dataset CSV `csv-2026-12-06` và DB `2026-12-06#1`. So `status`, `reason`, tập `record_id` của `evidence`, danh sách `record_id` của `candidates`.
- Bộ ca (1.967, nhập `MANUAL`): 1.800 ca split `test` của `data/benchmark/matching_controlled.csv`; 11 ca khớp chính xác dòng review; 96 ca supplement (48 hồ sơ × có/không xác nhận phạm vi; 47 `ALL_BATCHES`, 1 `CONDITIONAL`); 60 ca thiếu cờ (30 hồ sơ clean đầu tiên × không cờ / chỉ cờ tên và phạm vi).
- Kết quả: **0 sai lệch**. 11/11 ca review ra `UNCERTAIN SOURCE_REVIEW_REQUIRED`; `CONDITIONAL` luôn `UNCERTAIN`. 30 ca `MATCHED` trong nhóm thiếu cờ là ca "chỉ cờ tên và phạm vi": với `MANUAL`, M2 chỉ cần `scope_verified` (hợp đồng mục 7.1). Đây là kiểm tra tương đương giữa hai nguồn dữ liệu, **không** phải độ chính xác; không đưa lên trang Research như số liệu.

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `cases.csv` | Mỗi ca: nguồn ca, `equal`, status/reason/evidence/candidates hai bên | 1.967 | `case_id` |
| `summary.json` | SHA engine, phiên bản hai dataset, số ca theo nguồn, số sai lệch và `case_id` sai lệch, phân bố trạng thái phía DB, thời gian | 1 đối tượng | — |

### 2.8 `artifacts/metrics/e2e_mini_v1/` và `e2e_mini_v1_clahe/` (T2.08, 11/12/2026) — **SƠ BỘ**

- Cách tạo: `python src/evaluation/e2e_mini.py --labels data/eval/mini_e2e/labels.csv [--variant clahe --out artifacts/metrics/e2e_mini_v1_clahe] --preliminary "<lý do>"`. Engine `de6c3b6`, OCR PP-OCRv5 mobile Latin (RapidOCR, ONNX Runtime CPU), trích xuất `extract_app`, dataset `csv-2026-12-06`, nguồn `OCR`. `summary.json` ghi `labels_sha256` của `labels.csv` đã dùng.
- **Sơ bộ** (`"preliminary": true`): `validate_labels.py` của T1.05 thoát mã 1 (1/5 ảnh có lô in phun hoặc dập); nhãn do ChatGPT đọc từ ảnh, chưa được Hội/Tiên xác minh độc lập; 21 ảnh lấy từ Internet, không phải ảnh người dùng tự chụp. Không trình bày là độ chính xác OCR hay độ chính xác hệ thống. Khi T1.05 đạt, chạy lại vào thư mục mới (`e2e_mini_v4/`; `v2`, `v3` đã dùng cho engine v0.4, v0.6, mục 2.9–2.10).
- Mẫu số theo trường là số ảnh có nhãn không trống (trống = không có ground truth, không phải nhãn âm). Khớp chính xác (tỷ lệ khớp chuẩn hóa giống hệt):

| Trường | n có nhãn | original | clahe |
| --- | --- | --- | --- |
| Tên sản phẩm (`AVAILABLE`) | 5 | 0 | 0 |
| Tên nằm trong gợi ý OCR | 5 | 1 | 1 |
| Số lô | 3 | 1 | 1 |
| NSX | 16 | 3 | 4 |
| HSD | 13 | 2 | 2 |

- Trạng thái: 21/21 `UNCERTAIN MISSING_OR_UNVERIFIED_PRODUCT` ở cả hai kịch bản (chấp nhận nguyên OCR, mô phỏng; và không xác nhận). Lý do: OCR không bao giờ cho tên `AVAILABLE` khi bao bì không có nhãn "Tên sản phẩm" (hợp đồng mục 3.2), nên người dùng phải chọn hoặc nhập tên. Không có `NOT_MATCHED` nào. VN_001 chứa lô thu hồi thật `51700017C2` (VN-B015); OCR đọc đúng chuỗi nhưng dòng không có nhãn nên số lô `MISSING`, kết quả `UNCERTAIN`.
- Ngày bị `REVIEW_UNPARSED` phần lớn do nhãn và giá trị ở hai dòng (KI-10: chỉ gợi ý, không tự nhận), hoặc ngày dạng `DDMMYY` không dấu phân cách. clahe hơn original một ca NSX (VN_018), n nhỏ, chưa đủ để đổi mặc định.
- Thời gian (Windows 11, Python 3.14.0, CPU Intel): ảnh đầu 1,9 s (gồm khởi tạo OCR); 20 ảnh sau median 0,89 s, p95 3,3 s, max 6,5 s. 0 lỗi kỹ thuật (AVIF và WebP đọc được qua Pillow 12.3).

| Tệp | Nội dung | Số dòng | Khóa chính |
| --- | --- | --- | --- |
| `results.jsonl` | Mỗi ảnh: quality, print_type, thời gian, dòng OCR, theo trường (nhãn, dự đoán, trạng thái, khớp), gợi ý tên, status/reason/evidence hai kịch bản | 21 | `image` |
| `summary.json` | `preliminary` và lý do, n, phân bố quality/print_type, tỷ lệ theo trường, phân bố trạng thái, thời gian, ca lỗi, cấu hình | 1 đối tượng | — |

### 2.9 `artifacts/metrics/e2e_mini_v2/` và `e2e_mini_v2_clahe/` (hợp đồng v0.4, 11/12/2026) — **SƠ BỘ**

- Cùng lệnh, cùng 21 ảnh và `labels.csv` (cùng `labels_sha256`) với mục 2.8, chạy trên engine v0.4: gợi ý cho số lô/NSX/HSD không có nhãn (hợp đồng mục 3.2) và chốt chặn số lô KI-07 (mục 4.6). Engine `094f9a4` (commit v0.4, `src/` sạch). Vẫn **sơ bộ**, cùng lý do mục 2.8.
- Thêm chỉ số `in_candidates`: nhãn đúng nằm trong danh sách gợi ý của trường (trường không `AVAILABLE`), người dùng chọn được bằng một lần chạm. **Không** tính là trích đúng. v1 không ghi chỉ số này nên không so trực tiếp.

| Trường | n có nhãn | Khớp chính xác (original / clahe) | Nằm trong gợi ý (original / clahe) |
| --- | --- | --- | --- |
| Tên sản phẩm | 5 | 0 / 0 | 1 / 1 (gợi ý tên) |
| Số lô | 3 | 1 / 1 | 1 / 1 (VN_001 `51700017C2`, trước v0.4 là `MISSING`) |
| NSX | 16 | 3 / 4 | 3 / 2 |
| HSD | 13 | 2 / 2 | 2 / 2 |

- Có gợi ý sai (ví dụ VN_003: ảnh chỉ đọc được một ngày, ngày đó được gợi ý cho cả NSX và HSD; VN_009: thứ tự dòng OCR làm gợi ý NSX lấy ngày HSD). Vì vậy gợi ý không bao giờ tự điền.
- Trạng thái: vẫn 21/21 `UNCERTAIN` ở cả hai kịch bản, vì tên không tự `AVAILABLE`. Chốt chặn KI-07 không đổi kết quả mini-test (không ca nào `NOT_MATCHED`). 0 lỗi kỹ thuật.
- Thời gian (cùng máy mục 2.8, máy đang chạy việc khác nên dao động): ảnh đầu 1,9 s; 20 ảnh sau median 1,3 s, p95 4,5 s, max 8,8 s (clahe: 2,5 s; 1,4 / 4,7 / 8,7 s).
- Tệp như mục 2.8; `results.jsonl` thêm `candidates` và `in_candidates` theo trường.

### 2.10 `artifacts/metrics/e2e_mini_v3/` (hợp đồng v0.6, 11/12/2026) — **SƠ BỘ**

- Cùng 21 ảnh và `labels.csv` (cùng `labels_sha256`), biến thể `original`, engine v0.6: ngày đọc thêm dạng có dấu cách, trộn dấu và viết liền (`09 06.2027`, `221120`), cả ở giá trị sau nhãn mà trước đây `REVIEW_UNPARSED` (hợp đồng mục 3.2–3.3). Engine `c85a8af` (v0.6, gộp trên `AppMatcher` của Hội và T4.07). Vẫn **sơ bộ**, cùng lý do mục 2.8.
- So với v2: khớp chính xác không đổi (tên 0/5, số lô 1/3, NSX 3/16, HSD 2/13) vì gợi ý không bao giờ tự điền. Nhãn đúng nằm trong gợi ý: NSX 3 → **5**/16 (thêm VN_002 `2019-05-22`, VN_005 `2025-07-27`), HSD 2 → **4**/13 (thêm VN_001 `2027-06-09`, VN_002 `2020-11-22`). VN_013 có thêm gợi ý `2021-03-23` cho cả hai trường nhưng ảnh này không có nhãn ngày nên không chấm được. Vẫn 21/21 `UNCERTAIN`, 0 lỗi kỹ thuật.
- Thời gian: ảnh đầu 1,7 s; 20 ảnh sau median 1,0 s, p95 3,4 s, max 6,1 s.

---

## 3. `data/benchmark/`

| Tệp | Nội dung | Cách tạo | Số dòng | Khóa chính | Snapshot |
| --- | --- | --- | --- | --- | --- |
| `.gitkeep` | Tệp rỗng giữ thư mục | — | — | — | — |
| `matching_controlled.csv` | Benchmark văn bản có kiểm soát: mỗi hồ sơ clean sinh tối đa 10 kịch bản (dương: đúng, lô gõ sai, ký tự dễ nhầm OCR, thiếu lô, tên gõ sai; âm: lô gần, lô xa, sản phẩm lạ, lô của sản phẩm khác). Cân bằng 1.135 dương / 1.135 âm; `scope_verified` luôn True; chỉ tham chiếu hồ sơ clean | `python -m src.run_modeling` (không đối số; `src/evaluation/benchmark.py`), hoặc gián tiếp qua `run_evaluation --task matching` | 2.270 | `case_id` (`<record_id>:<scenario>`) | Thu hồi 06/12/2026 |
| `ocr_audit_template.csv` | Mẫu kiểm tay OCR cho 600 ảnh: cột `*_gt`, `*_visible`, `recall_truth`, `reviewer`, `evidence_note`. **Chưa điền** (0 dòng có `reviewer`) | `python -m src.run_audit` (chỉ tạo nếu chưa có) | 600 | `sample_id` | ViFoodLabel V2 |
| `vifoodlabel_audit_template.csv` | Mẫu kiểm tay mã lô, độ hiển thị mã lô, chất lượng ảnh, ground truth thu hồi. **Chưa điền** | `python -m src.run_preprocessing --dataset vifoodlabel` (`src/preprocessing/vifoodlabel_preprocessing.py`) | 600 | `sample_id` | ViFoodLabel V2 |
