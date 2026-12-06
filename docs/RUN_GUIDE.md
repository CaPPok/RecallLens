# RecallLens

Nhận diện thực phẩm thuộc lô thu hồi thông qua hình ảnh bao bì.

## Cài đặt

Python 3.10+ (khuyến nghị 3.11). Chạy từ thư mục gốc repository.

```bash
python -m venv .venv
```

Windows (PowerShell): `.venv\Scripts\Activate.ps1`  
Linux/macOS: `source .venv/bin/activate`

```bash
python -m pip install -r requirements.txt
```

## Dataset

Hai CSV thu hồi gốc nằm trong `data/raw/`. Tải [ViFoodLabel V2](https://data.mendeley.com/datasets/v97x4ys84h/2) (CC BY-NC 4.0) từ nguồn chính thức, đặt ZIP vào `data/external/ViFoodLabel_V2.zip` (không cần giải nén; không commit ZIP). Tuân thủ giấy phép và trích dẫn nguồn khi sử dụng.

## Các lệnh chạy chính

```bash
# Tiền xử lý và EDA toàn bộ
python -m src.run_data --dataset all

# Chỉ tiền xử lý
python -m src.run_preprocessing --dataset all

# Chỉ EDA (cần chạy tiền xử lý trước)
python -m src.run_eda --dataset all

# Chỉ một nguồn dữ liệu
python -m src.run_data --dataset recall
python -m src.run_data --dataset vifoodlabel

# Notebook và kiểm thử
jupyter notebook
python -m pytest -q
```

Notebook: chạy 01 → 02 → 03. Kết quả sinh vào `data/processed/`, `artifacts/figures/` và `artifacts/metrics/`.
