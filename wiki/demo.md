# Pipeline demo SSIIC khả thi nhất — tối 10/12/2026

Đề xuất cho cả nhóm. Căn cứ: trạng thái `origin/main` lúc `331aa05` và báo cáo [QA_2026-12-10.md](QA_2026-12-10.md).

## 1. Kết luận

Đi đúng luồng P0. **Tra cứu thủ công trên DB thật là trục chính; OCR ảnh thật là phần phụ.**

Trên `main` đã có: scanner (upload, xác minh, kết quả, tra cứu, danh mục), Django Admin, `import_recalls`, adapter DB `load_recall_dataset()` và khung Research. Chỗ hở duy nhất chặn cả demo là `src/modeling/app_api.py` (T2.05, Kim). Thiếu tệp này thì mọi lệnh `/scan/` và `/lookup/` với `RECALLLENS_ENGINE=real` đều trả trang lỗi `ARTIFACTS_MISSING`.

## 2. Pipeline

```
Điện thoại (LAN) → Django /scan/ → app_api.extract_images (RapidOCR PP-OCRv5, CPU)
   → trang xác minh: người dùng sửa và tự tick 3 ô (tên, số lô, phạm vi)
   → app_api.decide: M2 + chốt chặn review → so với SQLite (snapshot 06/12/2026, 286 hồ sơ)
   → MATCHED / NOT_MATCHED / UNCERTAIN + số văn bản, link nguồn, thông điệp bắt buộc

Tra cứu thủ công /lookup/ → cùng decide (input_source="MANUAL") → cùng trang kết quả
```

Cấu hình demo: `RECALLLENS_ENGINE=real`, `RECALLLENS_DATASET=db`, `DJANGO_DEBUG=False`, chạy `python app/manage.py runserver 0.0.0.0:8000 --insecure` (chỉ trong LAN hoặc hotspot).

## 3. Thứ tự làm tối nay

| # | Việc | Ai | Ước lượng | Ghi chú |
| --- | --- | --- | --- | --- |
| 1 | `app_api.decide` | Kim | ~1 giờ | Chép khung từ `app_api_mock.decide`, đổi 2 chỗ: dùng `dataset` được truyền vào (cache `RecallMatcher` theo `version`), báo `DATASET_EMPTY` khi DB rỗng. Có sẵn `validate_dataset`, `apply_review_guard` trong `src/modeling/app_contract.py` |
| 2 | Kiểm `/lookup/` | Kim | ~15 phút | Chạy 7 ca trong `docs/DEMO_SCRIPT.md` với `real` + `db`. **Mốc demo được: đủ 3 trạng thái trên DB thật** |
| 3 | `app_api.extract_images` | Kim | ~45 phút | `RapidEngine` tạo lười một lần, sau đó gọi `extract()`. Kiểm ≤ 4 ảnh, bọc lỗi thành `OCR_FAILED`/`INVALID_IMAGE` |
| 4 | Test tối thiểu | Kim | ~30 phút | Cờ chỉ lấy từ `confirmations` (vì `to_query` tự bật cờ khi có sửa), review `ALL_BATCHES` → `UNCERTAIN` (KI-01), DB rỗng → `EngineError("DATASET_EMPTY")` |
| 5 | Thử trên điện thoại thật qua LAN | Tiên + Kim | ~30 phút | Chụp 2–3 bao bì thật có số lô in rõ, đo thời gian OCR lần đầu và các lần sau. Ảnh chụp màn hình lưu vào `docs/evidence/gate1/` |
| 6 | Chốt chặn "mã lô có trong DB thì không trả `NOT_MATCHED`" | Kim, cần nhóm đồng ý | ~30 phút | Lỗi nặng nhất trong QA: tên gõ khác văn bản thì bỏ sót hồ sơ thu hồi (128/227 ca khi bỏ từ cuối của tên). Thay đổi hợp đồng: tăng version `docs/APP_INTEGRATION.md`. Không kịp thì ghi `docs/KNOWN_ISSUES.md` |

## 4. Kịch bản trên sân khấu

1. **Quét ảnh thật** (khoảng 1 phút): cho thấy OCR đọc tên, số lô, ngày; người dùng sửa và tự tick. Kết quả nhiều khả năng là `UNCERTAIN` hoặc `NOT_MATCHED`, vì sản phẩm cầm trên tay không nằm trong danh sách thu hồi. Trình bày trung thực đúng kết quả đó.
2. **Tra cứu thủ công** (khoảng 2 phút), theo `docs/DEMO_SCRIPT.md`:

   | Ca | Tên | Số lô | Kết quả mong đợi |
   | --- | --- | --- | --- |
   | Trùng lô | `Nestlé NAN OPTIPRO PLUS 2 800g` | `51700017C2` | `MATCHED` (VN-B015) |
   | Cùng tên, khác lô | `Nestlé NAN OPTIPRO PLUS 2 800g` | `60010017A1` | `NOT_MATCHED` |
   | Mã gần giống | `Michi viên khớp 1500 Extra` | `O725` (chữ O) | `UNCERTAIN`, chọn lại `0725` → `MATCHED` (VN-VP002) |
   | Hồ sơ cần rà soát | `BAVEGATO` | `0625` | `UNCERTAIN` (VN-VP028) |
   | Thu hồi toàn bộ | `Thực phẩm bổ sung Sữa hạt dinh dưỡng QA Gold` | (trống) | `MATCHED` (VN-S001) |

3. **Trang Research**: số M2 trên benchmark văn bản có kiểm soát, ghi rõ không phải số OCR (`artifacts/README.md` mục 0). OCR đầu-cuối hiển thị "chưa có số liệu".

## 5. Không nên làm

- **Không demo bằng `mock` + `db`.** Mock bỏ qua DB nên hồ sơ thu hồi thật sẽ ra "Chưa thấy trong dữ liệu".
- **Không in nhãn giả mang tên và mã lô thật để quét cho ra `MATCHED`.** Làm vậy vi phạm AGENTS.md quy tắc 9 (demo giả).
- **Không nêu độ chính xác OCR hay đầu-cuối.** Chưa đo (chờ T1.05, T2.08).

## 6. Dự phòng

Nếu tối nay chưa có `app_api`: dự phòng duy nhất trung thực là `RECALLLENS_ENGINE=mock` + `RECALLLENS_DATASET=csv`, có banner "DỮ LIỆU MÔ PHỎNG", chỉ để giới thiệu giao diện và luồng. Kèm theo: trang Research và slide EDA từ `artifacts/`.
