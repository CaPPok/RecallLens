# Bộ CSV kiểm thử import — T1.03, Hội (TV1)

Toàn bộ dòng là **DỮ LIỆU GIẢ LẬP**, không phải hồ sơ thu hồi thật. ID bắt đầu
bằng `TEST-`, sản phẩm và cơ quan ghi rõ giả lập; URL dùng `example.invalid`.
Chỉ dùng trong kiểm thử hoặc chế độ `RECALLLENS_ENGINE=mock`, không import vào
DB demo thật. Ngày `retrieved_at=2026-12-10` là ngày tạo fixture, không phải ngày
thu thập hồ sơ thật. Không dùng các dòng này để công bố số liệu OCR/end-to-end.

Mỗi thư mục có ba tệp `recall_batch_clean.csv`, `recall_batch_review.csv`,
`recall_supplement.csv`. Tệp không có dòng vẫn có header. Header gồm 62 cột,
cùng thứ tự với từng tệp snapshot trong `data/processed/`; UTF-8 BOM.
Đọc bằng `dtype=str`, `keep_default_na=False` để giữ ô rỗng và số 0 đầu.

## Kịch bản và kết quả kỳ vọng

| Kịch bản | Đầu vào | Đọc / hợp lệ / lỗi |
| --- | --- | --- |
| `leading_zero` | Hai dòng clean cùng tên, lô `0001`, `0725` | 2 / 2 / 0 |
| `duplicates` | Hai bản giống hệt cùng ID giữ bản đầu; hai bản cùng ID khác lô bỏ cả hai; cùng ID xuất hiện ở clean và review bỏ cả hai | 6 / 1 / 5 |
| `bad_rows` | Clean có một dòng hợp lệ và sáu dòng lỗi độc lập: ngày không tồn tại, thiếu lô, thiếu nguồn, thiếu tên, sai scope, sai cột dẫn xuất. Review thiếu lô và review `ALL_BATCHES` vẫn hợp lệ. Supplement `ALL_BATCHES`/`CONDITIONAL` thiếu lô hợp lệ; supplement `SPECIFIC_BATCH` bị loại | 12 / 5 / 7 |
| `same_name_diff_lot` | Cùng tên, khác `record_id`, lô `0001` và `0002`: không được gộp theo tên | 2 / 2 / 0 |
| `o_vs_0` | Cùng tên, lô chữ `O725` và số `0725`: giữ nguyên hai chuỗi khác nhau | 2 / 2 / 0 |

`expected.json` có khóa cấp đầu là tên kịch bản; `files.<tên CSV>` chứa `read`,
`valid` và đủ bảy bộ đếm lỗi theo `docs/DATA_SCHEMA.md` mục 4.2. `errors` chỉ rõ
tệp, dòng CSV (header là dòng 1), `record_id` và mã lỗi. Kỳ vọng được định nghĩa
theo hợp đồng, không lấy từ output importer để làm đáp án.

Các dòng nguồn giả lập được tính cột dẫn xuất bằng `prepare_table()` có sẵn ở
`src/preprocessing/recall_preprocessing.py`, không viết lại normalization và
không chạy hàm `run()` ghi snapshot. Bản sao/trùng ID được thêm sau bước này để
kiểm importer (tiền xử lý không nhận ID trùng). Riêng `TEST-BAD-DERIVED` cố ý có
`batch_number=0001`, `batch_key=9999` để nhận `derived_error`.

## Nghiệm thu từ gốc repo

```powershell
.venv/Scripts/python.exe data/test_fixtures/import/verify.py
```

Script kiểm 15 header, mã lô, kiểu chuỗi; tạo SQLite tạm và migrate; gọi CLI
`import_recalls --dry-run --data-dir <kịch bản> --json` cho cả năm kịch bản;
so từng bộ đếm và từng mã lỗi với `expected.json`. Hash DB phải giữ nguyên sau
mỗi dry-run. DB tạm được xóa khi kết thúc, không dùng `db.sqlite3` của ứng dụng.
Secret kiểm thử được sinh ngẫu nhiên trong tiến trình; không lưu hoặc in ra.
Script thoát 0 khi tất cả pass, khác 0 khi kiểm tra thất bại.

Nếu đã có DB kiểm thử được migrate riêng và cấu hình môi trường phù hợp,
có thể kiểm tra từng kịch bản bằng lệnh nghiệm thu trong PLAN:

```powershell
.venv/Scripts/python.exe app/manage.py import_recalls --dry-run --data-dir data/test_fixtures/import/leading_zero --json
```

So khóa `files` và các trường của `errors` với mục tương ứng trong
`expected.json`; `preview` phụ thuộc DB đang dùng nên không phải đáp án cố định.
Đây là kiểm thử import, không chứng minh quyết định matcher. Ca review
`ALL_BATCHES` vẫn phải được wrapper thật chặn `MATCHED` trong kiểm thử của TV2.
