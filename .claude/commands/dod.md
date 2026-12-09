---
description: Kiểm tra Definition of Done và quy tắc bất biến trước khi mở PR
---

Kiểm tra thay đổi hiện tại (`git diff` so với `main`) theo `AGENTS.md`:

1. Mọi file đã sửa nằm trong phạm vi sở hữu của vai đang làm (mục 3). Liệt kê file vi phạm nếu có.
2. Quy tắc bất biến (mục 2): tìm trong diff
   - chỗ biến lỗi kỹ thuật thành `NOT_MATCHED`;
   - chữ "an toàn" ngoài thông điệp bắt buộc;
   - `int(` áp lên mã lô, hoặc đọc CSV không có `dtype=str`;
   - cờ `*_verified` đặt True mặc định;
   - kết quả hoặc số liệu hardcode, mock không có nhãn "DỮ LIỆU MÔ PHỎNG";
   - secrets, đường dẫn tuyệt đối, ảnh hoặc file ZIP bị thêm vào git.
3. Chạy `python -m pytest -q` và các lệnh "Nghiệm thu" của task đang làm trong `PLAN.md`.
4. Báo cáo ngắn: Pass hoặc Fail theo từng mục, kèm file và dòng của vi phạm. Không tự sửa file ngoài phạm vi vai; không commit.
