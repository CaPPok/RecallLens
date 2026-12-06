# RecallLens

Nhận diện thực phẩm thuộc lô thu hồi thông qua hình ảnh bao bì.

## Setup

Python 3.14 (64-bit), CPU là môi trường mục tiêu. Chạy từ thư mục gốc repo. Nếu đã có `.venv` thì giữ nguyên.

```bash
python -m venv .venv
```

Windows (PowerShell): `.venv\Scripts\Activate.ps1` trước khi cài thư viện. Linux/macOS: `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
```

OCR (RapidOCR 3.10.0 + ONNX Runtime 1.32.0, PP-OCRv5 Latin; CPU, tải model lần đầu nếu cần):

```bash
python -m pip check
python -c "import rapidocr, onnxruntime; print(onnxruntime.__version__, onnxruntime.get_available_providers())"
```

Không cần PaddlePaddle/PaddleOCR. Chỉ giữ một gói OpenCV (`opencv-python-headless`); nếu đã cài `opencv-python` hoặc `opencv-contrib-python` thì gỡ các gói đó và cài lại `opencv-python-headless`.

## Dataset

Tải [ViFoodLabel V2](https://data.mendeley.com/datasets/v97x4ys84h/2), đặt ZIP tại `data/external/ViFoodLabel_V2.zip`. Không commit ZIP. Tuân thủ giấy phép và trích dẫn nguồn. Hai CSV thu hồi gốc đã có trong `data/raw/`.

## Run

```bash
# Data preprocessing & EDA (bỏ qua nếu đã có processed và EDA)
python -m src.run_data --dataset all
# Controlled text benchmark & matching evaluation
python -m src.run_evaluation --task matching
# OCR smoke test (not final metrics)
python -m src.run_evaluation --task ocr --limit 10
# OCR full evaluation (chỉ khi smoke test thành công, không có lỗi inference)
python -m src.run_evaluation --task ocr
# Optional manual ground truth template
python -m src.run_audit
# OCR with manually verified labels (when available)
python -m src.run_evaluation --task ocr --audit data/benchmark/ocr_audit_verified.csv
# Single image(s) / no web UI
python -m src.run_modeling --images path/to/image.jpg
# Tests and notebooks
python -m pytest -q
jupyter notebook
```

Kết quả trong `data/processed/`, `data/benchmark/` và `artifacts/`. Snapshot thu hồi chọn lọc; không xác nhận tình trạng an toàn hoặc thu hồi hiện hành.

Smoke test lưu riêng trong `artifacts/metrics/ocr_smoke_10/`, không dùng làm kết quả cuối. Kiểm tra `summary.json` và cột `error` trong `predictions.csv` trước khi chạy full.
