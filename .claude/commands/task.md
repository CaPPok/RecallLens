---
description: Thực hiện một task trong PLAN.md theo AGENTS.md (ví dụ /task T3.02)
argument-hint: <mã task, ví dụ T3.02>
---

Thực hiện task **$ARGUMENTS** trong `PLAN.md`.

1. Đọc `AGENTS.md`, mục task `$ARGUMENTS` trong `PLAN.md`, và các tài liệu mục đó ghi ở "Đọc trước".
2. Xác định vai (TV1–TV4) của task. Kiểm tra mọi file định sửa nằm trong phạm vi vai đó (AGENTS.md mục 3). Ngoài phạm vi: dừng và báo.
3. Kiểm tra "Phụ thuộc". Thiếu đầu vào thì nói rõ, chỉ làm phần không phụ thuộc, dùng mock hoặc fixture.
4. Lập kế hoạch tối đa 8 dòng rồi làm. Điều chưa biết (schema CSV, chữ ký hàm sẵn có, phiên bản gói): đọc code hoặc dữ liệu thật, không đoán.
5. Chạy đúng các lệnh ở mục "Nghiệm thu". Chỉ đổi `[ ]` thành `[x]` khi chúng pass. Ghi bằng chứng (lệnh, kết quả tóm tắt, git SHA nếu có) vào bảng Nhật ký cuối `PLAN.md`. Chưa xong thì đổi thành `[~]` và ghi lý do.
6. Kết thúc: liệt kê file đã sửa, lệnh đã chạy, phần chưa xong, blocker. Không commit hay push trừ khi người dùng yêu cầu.
