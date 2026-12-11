# Bằng chứng rà soát v0.8 — 11/12/2026

Môi trường chung: Windows 11 Home, Python 3.14 (`.venv`), Django 6.1.4. Múi giờ ICT (UTC+7).
Base Git SHA: `32ffab6` (main, PR #10 v0.7). Thay đổi chưa commit: toàn bộ v0.8 (engine, hợp đồng, scanner, trang chủ) + admin ADM-16..22 khôi phục từ stash@{0}.
Không commit, không push.

| Test ID | Input / điều kiện | Expected | Observed | Kết quả | Bằng chứng |
|---|---|---|---|---|---|
| SUITE-01 | `python -m pytest -q` (21:12–21:19) | Pass, trừ lỗi đã biết | 777 passed, 10 failed (cả 10 ở `tests/scanner/test_scanner_warmup.py`) | FAIL (10 lỗi đã xác minh nguyên nhân, xem WARM-01) | lệnh, đầu ra |
| WARM-01 | `test_scanner_warmup.py` tại `32ffab6` sạch (worktree riêng) | — | 10 failed: `AttributeError: module 'scanner.apps' has no attribute 'should_warm_up'` (7), `... 'scanner.engine_client' has no attribute 'warm_up'` (3) | Baseline FAIL, giống hiện tại | worktree `32ffab6` |
| WARM-02 | cùng file test trên `origin/fix/ki09-extraction-warmup` (`5554458`, PR #7, chưa merge vào main) | Pass | 10 passed | PASS | worktree `5554458` |
| SCAN-01 | `pytest tests/scanner --ignore=test_scanner_warmup.py` | Pass | 227 passed | PASS | |
| CONF-01 | Lô chỉ khoảng trắng + bấm xác nhận | Lô không được xác nhận | `batch_verified=False`, `batch_value=""` | PASS | `test_whitespace_only_value_is_never_confirmed` |
| CONF-02 | Giá trị OCR trạng thái SUGGESTED giữ nguyên + xác nhận | Không xác nhận; gõ lại thì được | như expected | PASS | `test_ocr_value_that_is_not_available_cannot_be_confirmed_unchanged` |
| CONF-03 | Enter trong ô số lô (trình duyệt, trang xác minh thật) | Không gửi form | Không có POST, vẫn ở trang xác minh | PASS | network log |
| SCOPE-01 | Hồ sơ không nêu điều kiện nào | Không hỏi; hiện nguồn; POST 400 | như expected | PASS | `test_record_without_conditions_...` |
| SCOPE-02 | Nhiều hồ sơ khớp | Không hỏi; POST 400 cho từng hồ sơ | như expected | PASS | `test_multiple_records_...` |
| SCOPE-03 | Phiên khác gửi câu trả lời | 404, không đổi | như expected | PASS | `test_scope_answer_from_another_session_is_not_found` |
| SCOPE-04 | Hai tab, trả lời tab 1; gửi hồ sơ tab 1 vào tab 2 | Tab 2 không đổi; 400 | như expected (test + trình duyệt: tab 2 VN-VP015 giữ câu hỏi, POST giả mạo VN-VP066 → 400) | PASS | test + trình duyệt |
| SCOPE-05 | Gửi lại cùng câu trả lời | Cùng kết quả | như expected | PASS | `test_same_answer_posted_twice_is_idempotent` |
| SCOPE-06 | Review / có điều kiện | Không hỏi, không MATCHED, vẫn hiện lý do + nguồn | như expected | PASS | `test_review_and_conditional_results_still_show_source_and_reason` |
| E2E-01 | Trình duyệt (pane trong app), ảnh tổng hợp "HAGASCONE FORTE / Số lô: 02125 / NSX / HSD", OCR thật | OCR đọc lô; tên chỉ là gợi ý | lô 02125, tên trống (gợi ý) | PASS | |
| E2E-02 | Gõ tên, ngày sai so với hồ sơ, xác nhận | UNCERTAIN ATTRIBUTE_CONFLICT | như expected | PASS | |
| E2E-03 | Sửa NSX/HSD đúng hồ sơ, xác nhận → câu hỏi phạm vi VN-VP066 → "Phù hợp" | VERIFY_NOTICE_SCOPE → MATCHED | như expected | PASS | |
| E2E-04 | Quay lại sửa lô 02126, "Đối chiếu khi chưa xác nhận" | Không dùng lại xác nhận/phạm vi cũ | UNCERTAIN NEAR_CANDIDATES_VERIFY, ứng viên VN-VP066, phạm vi "Chưa trả lời" | PASS | |
| E2E-05 | Ảnh trống (xám) | Không lỗi, không NOT_MATCHED | UNCERTAIN MISSING_OR_UNVERIFIED_PRODUCT | PASS | |
| E2E-06 | Điện thoại thật qua LAN, ảnh bao bì thật, nút Back trình duyệt | — | — | NOT RUN | cần người dùng |
| MUT-01 | `lot_mutations.py --detailed` | 0 NOT_MATCHED sai; gốc trong ứng viên | 3.091 UNCERTAIN; gốc trong ứng viên 3.091/3.091; 0 lỗi kỹ thuật | PASS | `lot_mutations_v2.json` |
| BENCH-01 | `matching_app.py` v0.7 (32ffab6) vs v0.8 | Không đổi trạng thái ngoài ý muốn | test/dev 0 thay đổi; KI-07 3 NOT_MATCHED → UNCERTAIN | PASS | `benchmark_v07_vs_v08.json` |
| MIG-01 | DB cũ: code `32ffab6` migrate + `import_recalls` (286 hồ sơ), rồi code hiện tại `migrate` (0003) | Giữ dữ liệu | 286 hồ sơ, 177 lô có số 0 đầu, version `2026-12-06#1`, 62 khóa, mọi giá trị là str; 3 nhóm quyền | PASS | DB tạm trong scratchpad |
| MIG-02 | Rollback 0003 → 0002 → 0003 | Không mất dữ liệu | như MIG-01 | PASS | |
| MIG-03 | DB mới, migrate + import | 286 hồ sơ | 286; `integrity_check` ok, không lỗi khóa ngoại | PASS | |
| STASH-01 | Đối chiếu từng dòng v0.7 upstream (`9d99636..32ffab6`) với cây làm việc | Mọi dòng có mặt, trừ phần v0.8 thay thế có chủ đích | Chỉ thiếu các dòng của luật "tick ô lô → so chính xác" (v0.7) và test của luật đó | PASS | |
| CHK-01 | `manage.py check`, `makemigrations --check --dry-run`, `git diff --check` | Sạch | Sạch | PASS | |
