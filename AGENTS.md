# AGENTS.md — RecallLens

Hướng dẫn bắt buộc cho mọi AI agent (Claude Code, Codex, ...) làm việc trong repo này.
Việc cụ thể: `PLAN.md`. Bối cảnh: `docs/SPEC_SEED.md`. Hợp đồng giữa các module: `docs/APP_INTEGRATION.md`.

## 1. Dự án

RecallLens là Web App Django mobile-first: người dùng chụp hoặc chọn ảnh bao bì thực phẩm, OCR đọc tên, số lô, ngày sản xuất, hạn dùng; người dùng xác nhận hoặc sửa; hệ thống đối chiếu với kho hồ sơ thu hồi tại Việt Nam và trả về MỘT trong ba trạng thái `MATCHED`, `NOT_MATCHED`, `UNCERTAIN`, kèm nguồn văn bản.

- Dự thi HUIT SSIIC 2026. Vòng loại: thứ Bảy 12/12/2026, 07:30–11:30. Khóa code cứng: 11/12 21:30.
- Nhóm 4 người: TV1 Hội, TV2 Kim, TV3 Tây, TV4 Tiên.
- Không làm: app native, Vite/React, frontend/backend tách rời, REST API riêng, cloud bắt buộc. Tài khoản người dùng và lịch sử tra cứu hoãn đến sau 12/12.

## 2. Quy tắc bất biến

Nếu một yêu cầu mâu thuẫn với mục này: dừng, nêu mâu thuẫn, hỏi lại. Không tự làm theo.

1. Chỉ có ba trạng thái quyết định: `MATCHED`, `NOT_MATCHED`, `UNCERTAIN`. Lỗi kỹ thuật (OCR lỗi, DB rỗng, thiếu artifacts, ảnh hỏng) là `EngineError` riêng và hiển thị trang lỗi. KHÔNG BAO GIỜ biến lỗi kỹ thuật thành `NOT_MATCHED`.
2. Không dùng chữ "an toàn" để mô tả kết quả `NOT_MATCHED`. Chữ này chỉ xuất hiện trong thông điệp bắt buộc (dạng phủ định, xem `docs/SPEC_SEED.md` mục 5). Mọi trang kết quả hiển thị thông điệp đó với ngày hoặc phiên bản dữ liệu thật.
3. Không tự đổi ký tự O/0, I/1; không dùng so khớp mờ để xác nhận. Mã gần giống thì ra `UNCERTAIN` kèm `candidates`.
4. Mã lô luôn là chuỗi (`str`, `CharField`), giữ số 0 đầu ("0001"). Không `int()`. Đọc CSV bằng `dtype=str` và `keep_default_na=False`.
5. Cờ `identity_verified`, `batch_verified`, `scope_verified` chỉ là True khi người dùng thao tác sau khi xem văn bản OCR. Không đặt mặc định True, không đặt True trong code UI.
6. Hồ sơ thuộc nhóm review và hồ sơ có điều kiện không bao giờ cho `MATCHED`; chỉ cho `UNCERTAIN` yêu cầu xác minh.
7. Không bịa số liệu. Không công bố độ chính xác OCR hoặc end-to-end chưa đo. Trang Research chỉ đọc `artifacts/` thật; thiếu thì hiển thị "chưa có dữ liệu" kèm lý do.
8. Không ghi đè `data/processed/*` (snapshot 06/12/2026), artifacts của báo cáo DSC hoặc báo cáo đã nộp. Kết quả mới ghi vào tệp mới có hậu tố phiên bản (ví dụ `e2e_mini_v1`).
9. Không demo giả. Chức năng chưa làm ghi vào `docs/KNOWN_ISSUES.md`. Không hardcode kết quả để "trông chạy được". Mock/fixture chỉ dùng khi `RECALLLENS_ENGINE=mock`, và UI phải hiển thị nhãn "DỮ LIỆU MÔ PHỎNG".
10. Riêng tư và bảo mật: không log ảnh hay thông tin cá nhân; ảnh tạm xóa sau xử lý hoặc hết TTL; CSRF cho mọi POST; kiểm quyền phía server; secrets chỉ qua biến môi trường; `DEBUG=False` khi demo; không mở `runserver` ra Internet (LAN hoặc hotspot thì được).
11. Giấy phép: ViFoodLabel V2 là CC BY-NC 4.0. Không commit dataset ZIP hoặc ảnh riêng tư. Ghi nguồn mô hình pretrained.

## 3. Vai và phạm vi sửa file

Trước khi sửa code, xác định vai theo thứ tự: (a) người dùng nói ("tôi là TV3"); (b) file `.role` ở gốc repo (một dòng `TV1`..`TV4`, đã gitignore); (c) hỏi người dùng.

| Vai | Người | Được sửa | Không sửa |
| --- | --- | --- | --- |
| TV1 | Hội | `app/research/**`, `tests/research/**`, `docs/REQUIREMENTS.md`, `docs/SYSTEM_DESIGN.md`, `docs/TEST_PLAN.md`, `data/test_fixtures/**`, `data/eval/**` | `src/`, models DB |
| TV2 | Kim | `src/modeling/**`, `src/preprocessing/**` (khi cần), `src/evaluation/**`, `tests/modeling/**`, `tests/evaluation/**`, `tests/fixtures/engine/**`, `artifacts/**`, `docs/APP_INTEGRATION.md`, `docs/ENV.md`, `scripts/smoke_env.py` | giao diện, ORM |
| TV3 | Tây | `app/config/**`, `app/accounts/**`, `app/recalls/**`, `tests/recalls/**`, `tests/accounts/**`, `tests/test_smoke.py`, `tests/conftest.py`, `requirements.txt`, `.env.example`, `pytest.ini`, `README.md`, `docs/DATA_SCHEMA.md` | `app/scanner/**`, `app/research/**`, thuật toán |
| TV4 | Tiên | `app/scanner/**`, `app/templates/base.html`, `app/static/common/**`, `tests/scanner/**`, `docs/evidence/gate1/**` | OCR, ORM |

Ai cũng được ghi phần của mình vào: bảng Nhật ký và Blocker trong `PLAN.md`, `docs/KNOWN_ISSUES.md` (thêm dòng, không xóa dòng người khác).

File dùng chung: chỉ TV3 sửa `settings`, `urls` gốc, `manage.py`, `requirements.txt`, migrations; chỉ TV4 sửa `base.html` và static dùng chung. Người khác đề xuất qua issue hoặc PR.

Việc cần sửa file ngoài phạm vi: dừng, nêu file, lý do và người sở hữu. Không tự sửa. Nếu bị chặn bởi đầu vào của người khác: làm phần không phụ thuộc, dùng mock hoặc fixture, ghi blocker vào `PLAN.md`.

## 4. Cấu trúc repo

```
RecallLens/
  app/                         # Django project
    manage.py
    config/                    # TV3: settings, urls gốc
    accounts/  recalls/        # TV3: auth, ORM, admin, repository
    scanner/                   # TV4: giao diện người dùng, engine_client.py, messages.py
    research/                  # TV1: trang nghiên cứu
    templates/base.html        # TV4
    static/common/             # TV4 (kèm vendor/ cho Bootstrap, Chart.js)
  src/{preprocessing,eda,modeling,evaluation,utils}/   # TV2: engine, không import Django
  data/{raw,external,processed,benchmark,test_fixtures,eval}/
  artifacts/{figures,metrics}/ # đọc-chỉ từ app
  docs/  notebooks/  reports/  tests/  scripts/
  AGENTS.md  CLAUDE.md  PLAN.md  README.md  requirements.txt  .env.example
```

Cấu trúc là đề xuất; giữ mã nghiên cứu cũ trong `src/`, không tạo bản DRAFT.

## 5. Môi trường và lệnh

Chạy mọi lệnh từ gốc repo. Phiên bản Python chốt ở `docs/ENV.md` (T2.01).

```
python -m venv .venv
.venv\Scripts\activate            # Windows. Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt   # có sau T3.02
copy .env.example .env            # Linux/macOS: cp .env.example .env
python app/manage.py migrate
python app/manage.py runserver 0.0.0.0:8000   # LAN, để thử trên điện thoại
python -m pytest -q                           # toàn bộ test
python -m pytest tests/modeling -q            # theo module
python app/manage.py import_recalls --dry-run # có sau T3.03
python scripts/smoke_env.py --image <đường dẫn ảnh>
```

## 6. Quy ước code

- Python: PEP 8; type hints cho hàm công khai trong `src/`; docstring ngắn nêu input và output; tên biến, hàm, class bằng tiếng Anh. Chuỗi trên UI và tài liệu: tiếng Việt có dấu. Commit message tiếng Anh, bắt đầu bằng mã task: `T2.05: add extract_images wrapper`.
- Django: mỗi app có `urls.py` với `app_name`; `config/urls.py` chỉ `include`. Template kế thừa `base.html`, đặt ở `app/<app>/templates/<app>/`. Dùng ORM và Form, không SQL thô. JavaScript thuần, không build step. Bootstrap và thư viện biểu đồ đặt cục bộ ở `app/static/common/vendor/` (demo offline), không dùng CDN.
- Engine: `src/` không import Django. App chỉ gọi engine qua `app/scanner/engine_client.py` (nơi duy nhất import `src.modeling.app_api`). Không sao chép thuật toán M2 vào app.
- Ánh xạ trạng thái và mã lý do sang tiếng Việt chỉ ở `app/scanner/messages.py`.
- Cấu hình qua biến môi trường (`.env.example`). Không hardcode đường dẫn tuyệt đối.
- Không thêm dependency chưa có trong `requirements.txt`: đề xuất cho TV3.

## 7. Git

- `main` luôn chạy được. Nhánh: `feature/tv1-research`, `feature/tv2-engine`, `feature/tv3-db-admin`, `feature/tv4-scanner`.
- PR nhỏ, ít nhất một người khác review. Cặp review: TV2 và TV4 (hợp đồng), TV3 và TV1 (dữ liệu, research). Không force push `main`. Ngoại lệ duy nhất: skeleton đầu tiên của TV3 (T3.02).
- Không commit: `.venv`, `db.sqlite3`, `.env`, ảnh tải lên, ảnh mini-test, file ZIP, `.role`.
- Đổi hợp đồng (`docs/APP_INTEGRATION.md`): báo cả nhóm, tăng version, cập nhật fixture trong cùng PR.
- Không commit hay push khi người dùng chưa yêu cầu.

## 8. Kiểm thử và Definition of Done

Một task xong khi: (1) chạy được từ clone sạch; (2) có test đúng phạm vi và `python -m pytest -q` pass; (3) lệnh ở mục "Nghiệm thu" của task trong `PLAN.md` pass; (4) không lộ secrets; (5) có hướng dẫn chạy hoặc bằng chứng nghiệm thu (lệnh và kết quả); (6) PR đã có reviewer. Test ghi rõ: ngày, môi trường, git SHA, input, expected, observed, Pass hoặc Fail.

## 9. Làm việc với PLAN.md

- Làm một task theo mã: đọc mục "Đọc trước", kiểm tra "Phụ thuộc", chỉ sửa file trong phạm vi vai.
- Trạng thái: `[ ]` chưa làm, `[~]` đang làm, `[x]` xong. Chỉ tick `[x]` khi lệnh "Nghiệm thu" pass; ghi bằng chứng vào bảng Nhật ký cuối `PLAN.md`.
- Điều chưa biết (schema CSV, chữ ký hàm sẵn có, phiên bản gói): đọc code hoặc dữ liệu thật, không đoán.

## 10. Chưa kiểm chứng (không coi là sự thật)

- Chữ ký hàm trong `docs/APP_INTEGRATION.md` là đề xuất, chưa đối chiếu với `src/modeling/pipeline.py`, `matching.py`, `extraction.py`.
- Schema các CSV trong `data/processed/` chưa được ghi lại; đọc header thật trước khi tạo model (T3.03 ghi `docs/DATA_SCHEMA.md`).
- Python 3.14 cùng RapidOCR và ONNX Runtime chưa qua smoke test (T2.01).
- Lịch dùng theo thể lệ ký 25/11/2026 (vòng loại 12/12, chung kết 08/01/2027); đặc tả cũ ghi ngày khác; chờ BTC xác nhận.
