@AGENTS.md

# Ghi chú riêng cho Claude Code

- Làm một task: `/task <mã>` (ví dụ `/task T3.02`). Trước khi mở PR: `/dod`.
- Trả lời người dùng bằng tiếng Việt, ngắn gọn: nêu file đã sửa, lệnh đã chạy, điều chưa xong.
- Với việc nhiều bước, dùng task list; kết thúc bằng bằng chứng nghiệm thu thay vì kể lại từng bước.
- Không commit hay push khi người dùng chưa yêu cầu. Không bao giờ force push.
- Không đọc `.env`. Khi cần biết biến cấu hình, đọc `.env.example`.
