# RecallLens – T1.05: Mini E2E (VN web images)

**Bản bàn giao 11/12/2026 – chưa đạt toàn bộ nghiệm thu.** Phạm vi theo yêu cầu điều chỉnh của Hội: cho phép ảnh bao bì thực phẩm lưu hành tại Việt Nam từ Internet, ưu tiên bao bì tiếng Việt; không trình bày là ảnh nhóm tự chụp. Cần nhóm xác nhận và cập nhật PLAN/SPEC_SEED/REQUIREMENTS. Không sử dụng để train OCR.

## Dữ liệu

- Nhận 25 ảnh VN_001–VN_025 từ Hội, đối chiếu tên với `sources_vietnam_T1.05.csv`. Giữ nguyên bytes 21 ảnh được chọn, không chỉnh ảnh; giữ ID cũ, không đánh lại số. URL nguồn là cột `source_url`; CSV nguồn ban đầu chứa URL ảnh trực tiếp và ứng viên dự phòng. Chưa kiểm tra quyền phân phối lại từng ảnh, giữ dữ liệu ngoài git; ghi nguồn và kiểm tra quyền trước khi công bố.
- Một số ảnh có khung/mũi tên của bài viết, ảnh studio hoặc bàn tay/ngón tay không định danh; không có khuôn mặt. Nhóm cần chấp nhận ngoại lệ đối với yêu cầu cũ về ảnh không có người. Không tuyên bố mẫu đại diện cho ảnh người dùng tự chụp.
- Nhãn do ChatGPT đọc trực quan ảnh, chưa được Hội/Tiên xác minh độc lập. Không lấy prediction OCR hoặc thông tin trong DB làm nhãn ảnh. VN_001 có mã lô đọc được trên ảnh và đối chiếu thêm thông báo chính thức để xác nhận ý nghĩa của mã, nhưng tên sản phẩm vẫn để trống vì không xuất hiện trong ảnh.

## Schema (đề xuất, cần Kim xác nhận với T2.08)

| Cột | Quy tắc |
|---|---|
| image_filename | Tên file chính xác, gồm phần mở rộng |
| product_name | Tên đọc được trực tiếp từ ảnh (có thể là tên chung trên nhãn); nếu chỉ thấy thương hiệu hoặc tên ở trang web thì để trống |
| batch_number | Mã lô đọc được và có căn cứ nhận biết là mã lô; giữ nguyên ký tự, số 0 đầu, không coi mã phụ là lô |
| manufacture_date, expiry_date | Ngày đầy đủ YYYY-MM-DD; năm 2 chữ số dùng quy ước 20xx cho các ca trong tập này; không suy ra ngày từ thời hạn tương đối |
| quality | clear (vùng chữ tương đối rõ), blur (vùng chữ khó đọc do mờ/tương phản), tilt (góc chụp nghiêng); nhãn chủ quan, không phải phép đo độ mờ |
| print_type | printed (nét in thường hoặc chưa xác định được kỹ thuật), inkjet (có dấu hiệu chữ phun mực), embossed (dập trên bề mặt); nếu không có mã lô, phân loại theo chữ/mã quan sát được. VN_010 có NSX viết tay trên nền nhãn in, ghi chú riêng. |
| source_url | URL trang nguồn |
| notes | Giải thích trường trống, chuỗi ngày gốc, trường hợp khó và nguồn xác minh bổ sung nếu có |

Trường trống nghĩa là chưa có ground truth xác minh được (không nhìn thấy, không đọc được hoặc không biết ý nghĩa); không phải nhãn âm và không phải bằng chứng sản phẩm an toàn. Đọc CSV bằng `pd.read_csv(..., dtype=str, keep_default_na=False, encoding='utf-8-sig')` để giữ 0 đầu. Khi đo exact match, ghi rõ mẫu số từng trường, chỉ dùng nhãn không trống và thống nhất dự đoán ngày ISO (hoặc đối chiếu raw riêng); không tự điền nhãn bằng nguồn trang web. Không lấy mẫu không có tên đầy đủ để báo độ chính xác nhận diện sản phẩm đầy đủ. Không tính độ chính xác recall end-to-end khi chưa có ground truth tình trạng thu hồi độc lập. M2 cho biết phân bố trạng thái, không phải accuracy.

## Sàng lọc

| ID | Quyết định |
|---|---|
| VN_019 | Loại khỏi tập chính: Enzicoba là thuốc (SĐK QLSP-938-16), xem https://www.pharmacity.vn/enzicoba-4-vi-x-15-vien.html |
| VN_021 | Loại khỏi tập chính: ảnh ghép nhiều góc, có thể dùng demo minh họa riêng; mã nhìn thấy 23495K80, USE BY 1JUN2022, không ghép thành ground truth của một ảnh chụp đơn |
| VN_024 | Loại: ảnh studio, các ô lô/NSX/HSD chưa điền, tên không hiện rõ |
| VN_025 | Loại: ảnh chai chụp quá xa, không thấy tên và mã biến đổi đủ rõ |

Các ảnh bị loại không được đưa vào `images/` hay labels.csv; Hội vẫn giữ ảnh gốc trong images.zip. 21 ảnh còn lại đều có thể giải mã bằng Pillow, không trùng SHA-256. Không có kiểm chứng trùng ảnh gần giống bằng thuật toán; sàng lọc bằng mắt.

## Nghiệm thu

Từ gốc repo chạy `python data/eval/mini_e2e/validate_labels.py` (Python dự án, pandas và Pillow). `VALIDATION_LOG.txt` chứa kết quả thực tế. Tổng 21 ảnh, 11 clear / 3 blur / 7 tilt, 12 printed / 8 inkjet / 1 embossed. Có 3 nhãn lô (VN_001, VN_016, VN_018), nhưng chỉ **VN_016** có nhãn lô và kiểu inkjet xác định đủ rõ theo quy tắc bảo thủ. Không đếm ảnh chỉ có ngày in phun vào điều kiện 5 ảnh có số lô in phun/dập. Cần thêm ít nhất 4 ảnh bao bì thật có mã LOT/Số lô in phun hoặc dập nổi rõ (ưu tiên đồng thời thấy tên sản phẩm và ngày), đặt VN_031–VN_034 hoặc ID chưa sử dụng, thêm nguồn và nhãn. Khi đó tổng 25 ảnh nếu giữ nguyên 21 ảnh hiện tại. Không dùng VN_019 để đủ số. Không nới tiêu chí ngầm.

Validator kiểm schema, enum, đường dẫn, file ảnh giải mã được, trùng tên/trùng bytes, ngày ISO, source URL, tổng và các ngưỡng. Validator không kiểm chứng ngữ nghĩa nhãn. Hiện exit code 1; chưa tick T1.05. Tiên cần kiểm tra chéo 10 ảnh theo kế hoạch; đề xuất ưu tiên VN_001, VN_003, VN_006, VN_007, VN_010, VN_013, VN_014, VN_016, VN_017, VN_018. Hội xác nhận các nhãn và phạm vi. Kim có thể kiểm tra tích hợp với mẫu hiện có, nhưng kết quả nếu chạy trước nghiệm thu phải ghi là preliminary; không ghi đè artifacts DSC. AVIF/WebP đã mở được bằng Pillow tại môi trường kiểm tra, cần kiểm tra hỗ trợ trên đường app thực tế.
