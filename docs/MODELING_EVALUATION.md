# RecallLens — Modeling & Evaluation

> Ghi chú phát triển nội bộ có AI hỗ trợ. Kiểm chứng trước khi sử dụng trong báo cáo. Không phải báo cáo chính thức.

## Phạm vi

Bản nền Modeling: RecallLens_Modeling_Evaluation.zip; bản cập nhật chuyển backend OCR sang RapidOCR + ONNX Runtime. Giữ nguyên 2 CSV raw, 3 notebook dữ liệu và logic EDA, ngoại trừ cập nhật API Matplotlib boxplot. TV2 đảm nhiệm OCR, extraction, matching, evaluation; app demo chưa triển khai. Không train/fine-tune. Không ExpDate. Không có DRAFT trong repo. Không tạo __init__.py. Các kết quả EDA đã được người dùng gửi từ máy thực: 238 dòng batch, 227 clean, 11 review, 48 supplement, 600 manifest; 30 batch collision, 27 cặp gần trong cùng tên, 170 dòng mã bắt đầu bằng 0. Dữ liệu ViFoodLabel: 362 nhãn tên, 94 ngày SX và 89 HSD chuẩn hóa được; không có ground truth số lô. Không dùng giá trị DB làm nhãn ảnh.

## Cách chạy

Mục tiêu Python 3.14 x64, CPU. Cài core và OCR theo RUN_GUIDE.md: RapidOCR 3.10.0 + ONNX Runtime 1.32.0; detection PP-OCRv5 mobile, classification PP-OCRv4 mobile, recognition PP-OCRv5 Latin mobile. Nguồn API: https://rapidai.github.io/RapidOCRDocs/main/en/install_usage/rapidocr/usage/ ; https://rapidai.github.io/RapidOCRDocs/main/en/model_list/ . Lần đầu có thể cần mạng tải model; không cần PaddlePaddle. Chạy `python -m src.run_evaluation --task ocr --limit 10` trước. Nếu smoke lỗi, gửi traceback và phiên bản Python, RapidOCR, ONNX Runtime; chưa chạy full. Full chạy `python -m src.run_evaluation --task ocr` sau khi smoke thành công. Có thể chạy `--task all` (matching trước OCR). Không cần chạy lại data nếu processed đang tồn tại. `python -m src.run_modeling` không tham số tạo benchmark; `--query path.json` chạy text matcher; `--images ...` chạy OCR và quyết định. `--corrections path.json --scope-verified` chỉ khi người dùng đã đọc nguồn và xác minh, không dùng như mặc định.

## Các module

- `src/modeling/ocr.py`: adapter RapidOCR, chuyển RGB/gray thành PIL RGB, trả text/confidence/polygon. Không giả lập kết quả OCR trong pipeline sản xuất.
- `src/modeling/extraction.py`: marker tiếng Việt/Anh, regex số lô, reuse classify_date; giá trị thô, trạng thái, candidates. Không tự chuyển O/0, I/1. Trường không nhãn rõ chỉ gợi ý các dòng OCR có chiều cao lớn, không tự xác định tên. Chưa hỗ trợ layout phức tạp hay tự ghép dòng nhãn–giá trị. Chữ in chìm không được đảm bảo nhận dạng.
- `src/modeling/matching.py`: M0 name-only (baseline), M1 exact name+lot (scope and attributes), M2 error-aware retrieval with verification. Các ngưỡng fixed trước thử nghiệm: SequenceMatcher >=0.85, Levenshtein <=1, top 10. Giữ nguyên số 0 đầu/dấu phân cách/case khi xác nhận; uppercase chỉ dùng tìm ứng viên. Ngày chỉ dùng khi có dữ liệu đối chiếu; khác ngày/quy cách/NSX => UNCERTAIN nếu mọi hồ sơ không tương thích. Review không tự xác nhận. ALL_BATCHES yêu cầu identity_verified và scope_verified; CONDITIONAL luôn review. M2 OCR yêu cầu người dùng xác minh tên, mã lô và phạm vi trước khi MATCHED; nếu lô đã xác minh không xuất hiện cùng danh tính chính xác, trả NOT_MATCHED dù có mã gần. Tên gần không tự xác nhận danh tính. M0/M1 dùng so sánh nghiên cứu, không gọi riêng để cảnh báo app.
- `src/modeling/pipeline.py`: API độc lập app nhận nhiều ảnh, OCR lines, fields, query, decision. `src/evaluation/`: build benchmark, metrics, matching evaluation, OCR evaluation. Scripts: run_modeling, run_evaluation, run_audit.

## Giao diện tích hợp TV4

```python
from pathlib import Path
from PIL import Image
from src.modeling.ocr import RapidEngine
from src.modeling.matching import RecallMatcher
from src.modeling.pipeline import analyze_images
from src.modeling.extraction import to_query
root = Path.cwd()
matcher = RecallMatcher.from_root(root)
engine = RapidEngine('cpu')  # cache/load once, not for every request
with Image.open('example.jpg') as im:
    result = analyze_images(engine, matcher, [im])
# Sau khi người dùng xác minh thông tin thực tế, không tự điền từ candidates:
# q = to_query(result['fields'], {'product_name': user_name, 'batch_number': user_batch}, scope_verified=user_scope_confirmation)
# decision = matcher.match(q, 'M2')
```

`decision`: method, status, reason, snapshot, evidence (record_id, product_name, batch_number, source_url, source_locator, reason, scope etc.), candidates (similarity/edit distance), disclaimer. Hiển thị lại giá trị người dùng sửa, source OCR/USER_INPUT phân biệt trong UI (corrections là đầu vào người dùng; không tính vào OCR accuracy). MATCHED = trùng hồ sơ snapshot đã xác minh; NOT_MATCHED = không tìm được hồ sơ trùng trong dữ liệu chọn lọc; UNCERTAIN = thêm ảnh/nhập lại/đọc nguồn. Không hiển thị 'an toàn', không tuyên bố thu hồi đang còn hiệu lực. Không cần làm web trong giai đoạn này.

## Benchmark văn bản (đã thực thi)

Tạo từ 227 dòng clean và kiểm tra mã âm với toàn bộ 238 dòng, loại scope ngoài batch khỏi benchmark chính. 10 ca mỗi bản ghi: positive exact, generic one-character typo, OCR confusable, missing lot, name typo; negatives same name far/near/confusable lot, lot thực của sản phẩm khác không thuộc tên đang xét, synthetic unknown product. Mã âm chỉ nghĩa là không có trong snapshot, không phải thực phẩm an toàn. Một số positive typo và negative near có cùng input quan sát và ground truth khác nhau có chủ đích để chứng minh không thể phân biệt bằng chuỗi đơn thuần. Tất cả ngày/quy cách/nhà SX trong benchmark lấy từ nguồn làm điều kiện kiểm soát, không phải OCR. Nhóm theo product_key: development 470 ca (37 tên), test 1800 ca (136 tên), không trùng nhóm; database tra cứu chung là snapshot, không phải train/test database. Tỷ lệ kịch bản do thiết kế, không đại diện thị trường. Không tối ưu ngưỡng trên test. Oracle-assisted thay thông tin đúng vào ca UNCERTAIN để mô phỏng giới hạn hỗ trợ, không phải nghiên cứu người dùng.

Kết quả test đã chạy trên CSV người dùng gửi (n=1800; 900 dương, 900 âm):

| Method | TP | FP | TN | FN | Abstain+ | Abstain- | Coverage | Recall (all positive) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| M0 | 720 | 720 | 180 | 180 | 0 | 0 | 100% | 80% |
| M1 | 180 | 0 | 900 | 540 | 180 | 0 | 90% | 20% |
| M2 | 180 | 0 | 540 | 0 | 720 | 360 | 40% | 20% |
| M2_ORACLE_ASSISTED | 900 | 0 | 900 | 0 | 0 | 0 | 100% | 100% |

M0 cảnh báo nhầm 720/900 âm vì thiết kế nhiều ca cùng tên. M1 loại cảnh báo nhầm nhưng bỏ sót ca lỗi. M2 chuyển 540 ca dương bị M1 bỏ sót sang UNCERTAIN, KHÔNG tăng recall tự động; độ bao phủ thấp. Oracle test đạt 100% chỉ vì cung cấp ground truth, không được báo cáo như chất lượng thực tế. Development vẫn có 10 ca dương chưa xác minh oracle do nhiều bản ghi cùng tên/lô. Đọc summary.csv, by_scenario.csv, errors_and_abstentions.csv. Precision/Recall/F1/FPR/FNR có điều kiện tính trên quyết định; coverage = (TP+TN+FP+FN)/n; recall toàn bộ dương = TP/(TP+FN+abstained_positive); missed_or_unconfirmed_positive_rate là phần bù. Không biến abstain thành TN; tỷ lệ cảnh báo nhầm toàn bộ âm = FP/(FP+TN+abstained_negative). Mẫu số 0 xuất null.

## OCR & End-to-End

Tách development/test theo thành phần liên thông của product_key và SHA-256 ảnh, cùng nhóm ảnh trùng không qua hai tập. Chạy original, gray_resize, CLAHE, adaptive_threshold trên development; chọn theo batch exact nếu có >=10 ground truth batch nhìn thấy được đã xác minh, nếu không dùng name text containment proxy; test original + variant đã chọn. Không dùng test chọn variant. Các nhãn JSON tên/ngày không bảo đảm xuất hiện nguyên văn trên ảnh, vì vậy proxy exact/CER chỉ là metric trích xuất so với nhãn dataset, không phải OCR transcription accuracy. OCR thất bại tính dự đoán rỗng và ghi error. Có bảng coverage, CER (trên trường có nhãn), exact accuracy, exact khi có dự đoán, latency. Khi chưa có audit, batch metrics n=0, null, end_to_end_status=NO_VERIFIED_RECALL_LABELS. Không biến 600 ảnh thành mẫu âm. Không sử dụng kết quả OCR stub như thực nghiệm.

Để audit: `python -m src.run_audit` tạo `data/benchmark/ocr_audit_template.csv` (600 dòng). Sao chép thành `ocr_audit_verified.csv`, chỉ điền ảnh đã xem rõ: reviewer, evidence_note, name_visible/batch_visible/mfg_visible/expiry_visible TRUE hoặc FALSE/UNKNOWN, product_name_gt, batch_number_gt (dạng string giữ 0), ngày ISO; recall_truth=1/0/UNKNOWN, recall_evidence (URL + locator + đối chiếu độc lập snapshot), source_record_id nếu 1, scope_verified TRUE chỉ khi đã xác minh. Không nhìn dự đoán OCR khi tạo GT. Nếu chưa xác định được danh tính/số lô thì để UNKNOWN. Không tự nhận biết mờ/in chìm từ Laplacian. Khi có ground truth thật, đánh giá theo ảnh thật; oracle assisted vẫn chỉ là mô phỏng. Để đo người dùng thật cần ghi correction/time/decision từ thao tác thực. Có thể bắt đầu audit tập nhỏ có ảnh đủ trường, ưu tiên chọn trước khi nhìn dự đoán; nếu không có ca dương thật thì không báo recall dương.

## Bàn giao kết quả

Gửi lại `artifacts/metrics/ocr/summary.json`, `variant_comparison.csv`, `predictions.csv`, `ocr_lines.jsonl` nếu cần phân tích lỗi, `end_to_end_summary.csv` nếu có, và audit đã xác minh. Không cần gửi ảnh hoặc dán log dài. `artifacts/metrics/ocr_smoke_*` chỉ dùng kiểm tra môi trường. Matching metrics đã chạy riêng. Không đưa data/processed hoặc artifacts vào zip source. Cần chạy lại trên máy khi muốn tái lập.

## Kiểm thử và giới hạn

16 tests đã đạt trong môi trường kiểm tra (gồm 8 test data/EDA cũ và 8 test mới). Đã chạy benchmark matching trên CSV thực, kiểm tra pipeline OCR bằng Stub trên 4 ảnh thật chỉ để kiểm tra luồng đọc ảnh/chia tập/xuất kết quả; không chạy model OCR thật vì môi trường thiếu thư viện/trọng số. Không có số liệu OCR thật hay End-to-End thật. Matplotlib boxplot đổi sang orientation và tick_labels, requirements >=3.10. Các hạn chế khác: dữ liệu thu hồi lệch sự kiện Vinpharma; tên nguồn có thể khác nhãn, OCR thiếu nhãn lô, parsing marker hạn chế, batch fuzzy ngưỡng chưa tối ưu, scope bổ sung cần người đọc xác minh. Không xây app.

## Cập nhật backend OCR

Bản này giữ nguyên Matching, dữ liệu, ngưỡng, benchmark và logic đánh giá. Adapter dùng cấu hình mô hình cố định, không dùng mặc định PP-OCRv6 của RapidOCR mới. Python 3.14 Windows x64 là môi trường mục tiêu; đã xác minh wheel ONNX Runtime trên PyPI, nhưng chưa chạy inference thật trên môi trường Windows của nhóm. Không xem kiểm thử adapter giả lập là kết quả OCR.

Kiểm thử bản cập nhật: 18/18 pytest pass trên Python 3.13.5 (Linux), gồm 2 test adapter mới dùng mock; chưa xác minh inference thật trên Python 3.14 Windows.

## Đối sánh trên app v2 · 11/12/2026

**Phiên bản.** App v0.4 ở `78285ba` đã có chốt KI-07 sau quyết định âm. App v2 hợp nhất ứng viên trong mọi nhánh, so ngày chuẩn và kiểm tra thuộc tính trước khi xác nhận thu hồi toàn sản phẩm. Hai đường chạy dùng chung cây quyết định trong `matching.py`. `AppMatcher` cung cấp luật bổ sung cho app. CLI nghiên cứu vẫn khởi tạo `RecallMatcher`. Trọng số OCR, bộ trích xuất và ngưỡng tìm ứng viên giữ nguyên.

**Thiết kế so sánh.** Dùng đúng 2.270 dòng trong `matching_controlled.csv`, giữ nguyên case_id, truth và split (470 development, 1.800 test). Cùng một driver gọi API công khai ở hai phiên bản, đưa sáu trường app hỗ trợ qua corrections, nguồn MANUAL, cờ phạm vi từ CSV, cờ tên/lô để False như truy vấn văn bản chưa xác minh. Đây là quy trình có kiểm soát, chưa đo hành vi người dùng. Benchmark DSC trực tiếp dùng matcher và còn mang các cột ngữ cảnh của nghiên cứu. So sánh tác động của thay đổi lần này bằng **hai dòng app**, tách khỏi M2 DSC đã công bố.

| Tập / phương pháp | n | TP | FP | TN | FN | AP | AN | Coverage | Recall toàn bộ dương | Cảnh báo nhầm toàn bộ âm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Test · M2 DSC đã công bố | 1800 | 180 | 0 | 540 | 0 | 720 | 360 | 40% | 20% | 0% |
| Test · app v0.4 | 1800 | 180 | 0 | 180 | 0 | 720 | 720 | 20% | 20% | 0% |
| Test · app v2 | 1800 | 180 | 0 | 180 | 0 | 720 | 720 | 20% | 20% | 0% |
| Development · app v0.4 | 470 | 45 | 0 | 47 | 0 | 190 | 188 | 19,57% | 19,15% | 0% |
| Development · app v2 | 470 | 45 | 0 | 47 | 0 | 190 | 188 | 19,57% | 19,15% | 0% |

AP/AN là dương/âm có trạng thái UNCERTAIN. Mẫu số Coverage là toàn tập. Recall dùng TP + FN + AP, tỷ lệ cảnh báo nhầm dùng TN + FP + AN. Giữa hai phiên bản app, số ca đổi trạng thái bằng 0 trên cả hai split; không có FN chuyển sang UNCERTAIN hoặc ca âm bị đổi quyết định. Trên tập test, cả hai có đúng source_record_id trong top 10 ở 900/900 ca dương. Đây là điểm truy xuất ứng viên; chỉ 180/900 ca dương được tự động xác nhận.

**Kiểm chứng KI-07.** Phép thử của nhóm xóa từ cuối, giữ nguyên tên nếu chỉ có một từ, giữ đúng lô và bật ba xác nhận mô phỏng, nguồn MANUAL. Tái chạy trên cả 227 dòng clean:

| Đường chạy | MATCHED | NOT_MATCHED | UNCERTAIN | Hồ sơ nguồn trong top 10 |
| --- | ---: | ---: | ---: | ---: |
| M2 DSC trực tiếp | 34 | 128 | 65 | — |
| App v0.4 | 34 | 3 | 190 | 223/227 |
| App v2 | 34 | 3 | 190 | 227/227 |

Ba ca còn âm là VN-VP015, VN-VP066 và VN-VP114. Tên rút gọn khớp chính xác một danh tính khác, và cả ba cờ đều đã xác nhận trong phép thử. Việc đưa hồ sơ nguồn vào danh sách giúp kiểm tra lại bằng chứng; app không thể tự biết người dùng vừa xác nhận sai danh tính. Ở biến thể xóa cả từ duy nhất, kết quả trước/sau đều là 3 âm, 224 cần xác minh. Số hồ sơ nguồn trong top 10 đi từ 187 lên 225/227. Hai ca ngoài top 10 minh họa giới hạn khi thiếu tên và nhiều hồ sơ dùng chung lô. Biến thể này được ghi với split riêng `ki07` trong CSV.

**Thời gian.** Trên máy Windows local, mỗi case đo một lần bằng perf_counter_ns quanh decide, ngoài thời gian I/O CSV và không chạy OCR. Median/p95 trên test là 6,58/9,75 ms ở v0.4 và 1,96/4,65 ms ở v2. Máy có tác vụ kiểm thử đồng thời trong lượt v2; chưa dùng số này làm cam kết hiệu năng.

**Tái lập.** Trong checkout có snapshot và môi trường đã cài, truyền đường dẫn tệp mới vào `python -m src.evaluation.matching_app <new.csv>`. Driver dùng chế độ tạo độc quyền và từ chối ghi đè. Để đo v0.4, dùng checkout riêng ở `78285ba` và chỉ chép driver `src/evaluation/matching_app.py` vào checkout đó. Tạo bảng ghép cặp bằng `python -m src.evaluation.matching_app <new-summary.json> --compare <before.csv> <after.csv>`. Phép QA lịch sử dùng cùng thiết lập ba cờ nhưng giữ tên một từ như phép QA gốc. Khi kiểm DSC, phát lại từng query của benchmark qua M0–M2 và oracle theo `matching_evaluation.py`, đối chiếu với predictions.csv: 9.080 dòng đồng nhất về trạng thái, lý do, số ứng viên và (khi có trong nguồn) ID bằng chứng/cờ có hồ sơ nguồn. Không so latency lịch sử.

**CSV/DB.** Chạy `src.evaluation.equivalence` với bản xuất mới từ `recalls.repository.load_recall_dataset()`: csv-2026-12-06 và DB 2026-12-06#1 cho cùng trạng thái, lý do, tập ID bằng chứng và thứ tự ID ứng viên ở 1.967/1.967 ca, kể cả 11 dòng review. Khi chạy lại, truyền `--db-json` là bản xuất từ DB và `--out` là thư mục mới.
