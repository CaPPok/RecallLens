# ENV.md — Môi trường đã chốt (T2.01)

Đo ngày 09/12/2026, git `0c73210`, người chạy: Kim (TV2). Lệnh kiểm tra: `python scripts/smoke_env.py`.

## Kết luận

**Chốt Python 3.14 (CPython 64-bit).** Mọi gói bắt buộc import được và OCR chạy trên CPU; `smoke_env.py` in `SMOKE: PASS`, thoát mã 0. Không cần lùi về 3.13.

## Máy đo

| Mục | Giá trị |
| --- | --- |
| Python | 3.14.0, CPython, 64-bit |
| Hệ điều hành | Windows 11 Pro 10.0.26200 (AMD64) |
| CPU / RAM | Intel Core i7-10750H @ 2.60 GHz / 15.8 GB |
| ONNX Runtime providers | `AzureExecutionProvider`, `CPUExecutionProvider` (engine chỉ dùng CPU) |

## Phiên bản gói đã chạy được

Cài bằng `pip install -r requirements.txt django` trên venv sạch; `pip check`: không lỗi.

| Gói | Phiên bản | Ghi chú |
| --- | --- | --- |
| Django | 6.1.4 | Chưa có trong `requirements.txt`; TV3 pin ở T3.02 |
| onnxruntime | 1.32.0 | đã pin |
| rapidocr | 3.10.0 | đã pin |
| Pillow | 12.3.0 | |
| numpy | 2.5.5 | |
| opencv-python-headless | 4.14.0.94 | chỉ giữ một gói OpenCV |
| pandas | 2.3.3 | |
| scipy | 1.18.1 | |
| rapidfuzz | 3.14.7 | |
| matplotlib | 3.11.2 | |
| pytest | 9.2.0 | |
| streamlit | 1.68.0 | demo cũ |

Đề xuất cho TV3 khi pin `requirements.txt` (T3.02): dùng đúng các phiên bản trên (`Django==6.1.4`, `Pillow==12.3.0`, `numpy==2.5.5`, `opencv-python-headless==4.14.0.94`, `pandas==2.3.3`, `pytest==9.2.0`). `pytest-django` và `python-dotenv` chưa cài ở bước này.

## Thời gian OCR

Model: PP-OCRv5 mobile / Latin (RapidOCR, ONNX Runtime CPU), biến thể ảnh `original`. Mỗi ảnh chạy 3 lần.

| Ca | Khởi tạo engine | Lần đầu | Các lần sau (median, n=2) |
| --- | --- | --- | --- |
| Lần chạy đầu sau khi cài (tải model) — ảnh tổng hợp 900×260 | 1.98 s | 8.60 s | 1.25 s |
| Đã có model — ảnh tổng hợp 900×260 | 1.74–1.96 s | 1.71–1.73 s | 1.13–1.16 s |
| Đã có model — ảnh tổng hợp 4000×3000 (cỡ ảnh điện thoại) | 1.74 s | 3.27 s | 2.62 s |

- Cả hai ảnh đều là **ảnh tổng hợp** do script vẽ (chữ đen trên nền phẳng), không phải ảnh bao bì thật. Số trên chỉ là mốc thô về tốc độ, không nói gì về độ chính xác OCR. Thời gian trên ảnh bao bì thật: **chưa đo** (chưa có ảnh trong repo; đo lại khi có ảnh T1.05 bằng `--image`).
- Ảnh tổng hợp "LOT 0725": OCR đọc ra `0725`, giữ số 0 đầu.
- Lần chạy đầu tải khoảng 12 MB model từ `modelscope.cn` vào `.venv/Lib/site-packages/rapidocr/models/`. **Máy demo phải chạy `python scripts/smoke_env.py` một lần khi có Internet** trước khi demo offline.
- Ảnh 4000×3000 chậm hơn khoảng 2 lần so với ảnh nhỏ: nên cân nhắc thu nhỏ ảnh trước OCR (T2.05/T2.06), sau khi đo trên ảnh thật.

## Lệnh tạo môi trường

Windows (PowerShell), từ gốc repo:

```
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt django
python -m pip check
python scripts/smoke_env.py                                   # phải in SMOKE: PASS
python scripts/smoke_env.py --image <ảnh bao bì> --runs 3     # đo thời gian trên ảnh thật
```

Linux/macOS: `python3.14 -m venv .venv` rồi `source .venv/bin/activate`; các lệnh còn lại giống trên. Sau T3.02 bỏ `django` khỏi lệnh cài vì đã nằm trong `requirements.txt`.

`smoke_env.py`: `--show-text` in tối đa 5 dòng OCR mỗi ảnh. Script không ghi ảnh ra đĩa, không log ảnh.

## Test hiện có trên Python 3.14

- `python -m pytest -q --ignore=tests/webapp`: 18 passed.
- `tests/webapp/test_contracts.py` lỗi khi thu thập test (`ModuleNotFoundError: recallguard`): `tests/webapp/conftest.py` thêm `parents[1] / "src"` (= `tests/src`) vào `sys.path` thay vì `src/`. Lỗi có sẵn, không liên quan phiên bản Python; thư mục này chưa có chủ trong AGENTS.md mục 3.
