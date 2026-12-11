# RecallLens

**Nhận diện thực phẩm thuộc lô thu hồi thông qua hình ảnh bao bì**

HUIT Data Science Challenge 2026 (DSC) · HUIT SSIIC 2026

RecallLens hướng đến hỗ trợ người tiêu dùng tại Việt Nam kiểm tra thông tin trên bao bì thực phẩm đóng gói có trùng với hồ sơ thu hồi đã công bố hay không. Hệ thống dự kiến sử dụng OCR tiền huấn luyện để trích xuất thông tin, chuẩn hóa và đối sánh tên sản phẩm, số lô cùng những điều kiện cần thiết như ngày sản xuất, hạn sử dụng, quy cách. Khi thông tin chưa rõ, người dùng có thể chụp thêm hoặc nhập tay.

## Chạy web app Django (SSIIC) từ clone sạch

Chạy mọi lệnh từ gốc repo, trong PowerShell. Python 3.14 theo [docs/ENV.md](docs/ENV.md).

### 1. Cài đặt (một lần)

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1                 # Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
copy .env.example .env                       # rồi đặt DJANGO_SECRET_KEY riêng; chạy thử: DJANGO_DEBUG=True
python app/manage.py migrate                 # tạo db.sqlite3 ở gốc repo (không commit)
python app/manage.py import_recalls --dry-run    # kiểm tra 3 tệp data/processed, không ghi DB
python app/manage.py import_recalls --backup     # nhập thật; --backup sao lưu DB vào backups/ trước
python app/manage.py createsuperuser         # tài khoản admin; repo không có mật khẩu mặc định
python -m pytest -q
```

Luôn dùng Python của `.venv`. Nếu chưa kích hoạt venv, gõ thẳng `.\.venv\Scripts\python.exe` thay cho `python`: lệnh `python` trần có thể là Python hệ thống (ví dụ 3.12) với bộ gói khác.

Lệnh `manage.py` (createsuperuser, changepassword, migrate…) hiện lời nhắc bằng tiếng Anh; giao diện web vẫn tiếng Việt. Muốn lời nhắc tiếng Việt: `$env:DJANGO_CLI_LANGUAGE="vi"`.

### 2. Chạy trên máy (localhost)

```powershell
.\.venv\Scripts\python.exe app/manage.py runserver 127.0.0.1:8000
```

Mở `http://127.0.0.1:8000`. Trang: `/` (trang chủ), `/scan/` (quét ảnh), `/lookup/` (tra cứu thủ công), `/catalog/` (danh mục), `/research/` (nghiên cứu), `/admin/` (quản trị dữ liệu).

### 3. Chọn engine và nguồn dữ liệu

Đặt trong `.env`, hoặc tạm thời cho một cửa sổ PowerShell bằng `$env:TÊN="giá trị"` (biến trong terminal được ưu tiên hơn `.env`).

| Mục đích | `RECALLLENS_ENGINE` | `RECALLLENS_DATASET` | Ghi chú |
| --- | --- | --- | --- |
| Demo, Cổng 2 | `real` | `db` | OCR thật + DB đã `import_recalls`. Cần chạy bước 1 trước |
| Engine thật, không cần DB | `real` | `csv` | Đọc thẳng `data/processed/*.csv` |
| Phát triển giao diện | `mock` | (bỏ qua) | Dữ liệu mẫu; mọi trang hiện nhãn "DỮ LIỆU MÔ PHỎNG" |

### 4. Thử trên điện thoại qua LAN

Điện thoại và máy tính cùng mạng Wi-Fi. Tìm IP của máy: `ipconfig` → dòng `IPv4 Address` của card Wi-Fi.

```powershell
$env:RECALLLENS_ENGINE="real"; $env:RECALLLENS_DATASET="db"; $env:DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,<IP-máy>"; .\.venv\Scripts\python.exe app/manage.py runserver 0.0.0.0:8010
```

Trên điện thoại mở `http://<IP-máy>:8010`.

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `Error: You don't have permission to access that port.` | Cổng đang bị dịch vụ Windows khác giữ (ví dụ 8000) | Đổi cổng (`8010`, `8088`…). Kiểm tra: `netstat -ano \| findstr :8000` |
| `DisallowedHost: Invalid HTTP_HOST header` | IP máy chưa có trong `DJANGO_ALLOWED_HOSTS` | Thêm IP vào biến như lệnh trên, hoặc vào `.env` |
| Điện thoại không mở được trang | Windows Firewall chặn Python | Khi Windows hỏi, cho phép **Private networks**; mạng Wi-Fi phải ở chế độ Private |
| Ô "Số lô" trống dù OCR đọc đúng mã | KI-09: nhãn "Số lô" bị OCR đọc mất dấu | Gõ tay số lô; xem `docs/KNOWN_ISSUES.md` |

Chỉ chạy trong LAN hoặc hotspot; không mở `runserver` ra Internet (AGENTS.md quy tắc 10). Demo với `DJANGO_DEBUG=False`: `runserver` không tự phục vụ static, thêm `--insecure` (chỉ trong LAN). Trước buổi demo, đặt mật khẩu admin đủ mạnh: `python app/manage.py changepassword <tên>`.

### 5. Tham khảo

- Quản trị dữ liệu: xem [docs/ADMIN_GUIDE.md](docs/ADMIN_GUIDE.md). `migrate` tự tạo ba nhóm quyền `DataEditor` (thêm, sửa), `DataReviewer` (duyệt review → clean), `DataAdmin` (cả hai, thêm nhập CSV qua web); xóa cứng chỉ superuser. Sao lưu và khôi phục: `backup_recalls <tệp>`, `restore_recalls <tệp> --yes`.
- Biến cấu hình: `.env.example`. Schema dữ liệu, import, Admin và read service: [docs/DATA_SCHEMA.md](docs/DATA_SCHEMA.md). Hợp đồng engine ↔ app: [docs/APP_INTEGRATION.md](docs/APP_INTEGRATION.md).
- Lệnh nghiên cứu (tiền xử lý, EDA, đánh giá): [docs/RUN_GUIDE.md](docs/RUN_GUIDE.md).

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