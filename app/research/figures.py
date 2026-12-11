"""Captions for figures published with the DSC snapshot."""
QUALITY = [
    ('01_completeness', 'Độ đầy đủ theo trường', '% dòng tập chính', 'Ngày sản xuất và hạn dùng có mức độ đầy đủ khác nhau.'),
    ('07_quality', 'Cờ chất lượng nguồn', 'dòng tập chính', 'Cờ thiếu hạn dùng và cờ xung đột giúp chọn hồ sơ cần kiểm tra.'),
    ('08_scope', 'Phạm vi thu hồi', 'dòng tập chính và bổ sung', 'Phạm vi toàn sản phẩm và phạm vi có điều kiện được lưu riêng.'),
    ('09_batch_pattern', 'Định dạng mã lô', 'dòng clean', 'Mã gồm toàn chữ số vẫn cần giữ nguyên dưới dạng chuỗi.'),
    ('10_batch_length', 'Độ dài mã lô', 'ký tự và dòng clean', 'Độ dài thay đổi theo mã, nên không đệm hoặc cắt mã theo một mẫu cố định.'),
]
LABELS = [
    ('01_label_completeness', 'Nhãn có nội dung', '% ảnh ViFoodLabel V2', 'Trường ngày có nội dung có thể chỉ dẫn tới vị trí in trên bao bì.'),
    ('02_date_states', 'Khả năng đọc ngày từ nhãn', 'ảnh ViFoodLabel V2', 'Chỉ nhóm AVAILABLE cung cấp ngày đã chuẩn hóa.'),
]
RECALL = [
    ('02_recall_events', 'Số bản ghi theo hồ sơ', 'dòng tập chính', 'Các hồ sơ đóng góp số dòng rất khác nhau.'),
    ('03_category', 'Nhóm sản phẩm', 'dòng tập chính', 'Thực phẩm bảo vệ sức khỏe xuất hiện nhiều nhất trong tập thu thập.'),
    ('04_manufacturer', 'Nhà sản xuất', 'dòng tập chính, tối đa 12 nhóm', 'Vinpharma chiếm phần lớn bản ghi trong snapshot.'),
    ('05_recall_type', 'Hình thức thu hồi', 'dòng tập chính', 'Hình thức theo yêu cầu của cơ quan quản lý chiếm đa số.'),
    ('06_notice_month', 'Tháng thông báo', 'dòng tập chính', 'Nhiều dòng cùng một văn bản có thể cùng rơi vào một tháng.'),
    ('11_batch_collision', 'Một mã lô gắn với nhiều tên', 'tên phân biệt trên mỗi mã, top 15 của clean', 'Chỉ đối chiếu mã lô có thể dẫn đến nhầm sản phẩm.'),
    ('12_multiple_batches', 'Một tên có nhiều mã lô', 'mã lô phân biệt trên mỗi tên, top 10 của clean', 'M0 có thể cảnh báo cả các lô khác cùng tên.'),
    ('13_shelf_life', 'Khoảng từ sản xuất đến hết hạn', 'ngày, dòng clean có đủ hai ngày', 'Phân bố chỉ mô tả nhóm có cặp ngày hợp lệ.'),
]
IMAGES = [
    ('03_megapixels', 'Độ phân giải', 'megapixel, ảnh ViFoodLabel V2', 'Độ phân giải giống nhau hạn chế so sánh ảnh theo số điểm ảnh.'),
    ('04_brightness', 'Độ sáng', 'mức xám trung bình, ảnh ViFoodLabel V2', 'Độ sáng toàn ảnh không xác định độ sáng tại vùng in mã.'),
    ('05_contrast', 'Độ tương phản', 'độ lệch chuẩn mức xám, ảnh ViFoodLabel V2', 'Chỉ số toàn ảnh mô tả độ phân tán cường độ sáng.'),
    ('06_sharpness', 'Độ nét ước lượng', 'phương sai Laplacian, ảnh ViFoodLabel V2', 'Ảnh ở đuôi thấp là ứng viên để rà soát thủ công.'),
    ('07_orientation', 'Hướng ảnh', 'ảnh ViFoodLabel V2', 'Ảnh dọc chiếm đa số, nên giao diện cần thuận tiện khi chụp dọc.'),
    ('scatter_megapixels_laplacian_var', 'Độ phân giải và độ nét', 'megapixel × phương sai Laplacian, ảnh ViFoodLabel V2', 'Độ phân giải không biến thiên nên không thể ước lượng tương quan Pearson cho cặp này.'),
]
