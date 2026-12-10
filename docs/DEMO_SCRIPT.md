# Kịch bản demo RecallLens (3 phút)

Demo chạy trên dữ liệu snapshot **06/12/2026** trong `data/processed/`. **Cần `RECALLLENS_ENGINE=real` và dữ liệu thật** (mock chỉ trả dữ liệu mẫu "SẢN PHẨM MẪU A…"). Các ca dưới đây dùng **Tra cứu thủ công** (`/lookup/`) với tên và mã có thật trong dữ liệu, nên không phụ thuộc vào chất lượng ảnh hay việc đã cài OCR. Phần OCR bằng ảnh thật nằm ở [Phụ lục](#phụ-lục-demo-bằng-ảnh-tùy-chọn).

## Chuẩn bị (trước khi lên trình bày)

1. Từ thư mục gốc repo, chạy app: `python app/manage.py runserver` (xem `app/scanner/README.md`). Banner "DỮ LIỆU MÔ PHỎNG" chỉ hiện khi `RECALLLENS_ENGINE=mock`; khi demo thật đặt `RECALLLENS_ENGINE=real`.
2. Mở http://127.0.0.1:8000/ và thu nhỏ trình duyệt về khổ điện thoại (DevTools → 360 px) hoặc mở trên điện thoại cùng mạng.
3. Mở sẵn 2 tab: **Trang chủ** (`/`) và **Tra cứu** (`/lookup/`).
4. Dán sẵn các chuỗi ở bảng dưới vào một file ghi chú để copy cho nhanh.

| Ca | Tên sản phẩm | Số lô | Tick | Kết quả mong đợi | Hồ sơ |
| --- | --- | --- | --- | --- | --- |
| 1. Trùng lô | `Nestlé NAN OPTIPRO PLUS 2 800g` | `51700017C2` | tên, lô, phạm vi | **MATCHED**: Tên, số lô và phạm vi đã xác nhận trùng hồ sơ | VN-B015 |
| 2. Cùng tên, khác lô | `Nestlé NAN OPTIPRO PLUS 2 800g` | `60010017A1` | tên, lô, phạm vi | **NOT_MATCHED**: số lô đã xác nhận không thuộc các lô được công bố | (không có) |
| 3a. Mã gần giống | `Michi viên khớp 1500 Extra` | `O725` (chữ O) | tên, lô | **UNCERTAIN**: Có hồ sơ gần giống | VN-VP002, VN-VP032 (lô `0725`) |
| 3a'. Chọn lại mã | (giữ nguyên) | chọn nút `0725` | tên, lô, phạm vi | **MATCHED** | VN-VP002 |
| 3b. Thiếu số lô | `Nestlé NAN OPTIPRO PLUS 2 800g` | (để trống) | tên, phạm vi | **UNCERTAIN**: Chưa có số lô | |
| 3c. Hồ sơ cần rà soát | `BAVEGATO` | `0625` | tên, lô, phạm vi | **UNCERTAIN**: Trùng hồ sơ đang được rà soát nguồn | VN-VP028 (CONFLICT_MFG) |
| 4. Thu hồi toàn bộ | `Thực phẩm bổ sung Sữa hạt dinh dưỡng QA Gold` | (để trống) | tên, phạm vi | **MATCHED**: thông báo thu hồi toàn bộ (mọi lô) | VN-S001, 519/TB-CCATVSTP |

Ca dự phòng có cùng hành vi:
- **3a:** `MICHI LEGO EXTRA` + `O725`.
- **3c:** `Lutemax EYE` + `0924` (VN-VP136).
- **1 khi chưa tick phạm vi:** cho ra UNCERTAIN "cần đọc và xác nhận phạm vi thông báo". Có thể dùng để nói về ô phạm vi.

Không dùng `MICHI CALCI Extra` + `0725` cho ca 3a. Tên này có 2 hồ sơ cùng lô nên ra "Nhiều hồ sơ cùng tên và số lô", không phải ca mã gần giống.

## Kịch bản

### 0:00–0:20 · Trang chủ

- **Thao tác:** Mở `/`. Lướt qua 3 bước hướng dẫn, các con số thống kê, ngày snapshot và dòng lưu ý.
- **Kết quả mong đợi:**
  - Hai nút lớn: "Kiểm tra sản phẩm" và "Tra cứu thủ công".
  - Thống kê: số hồ sơ theo lô, số hồ sơ thu hồi toàn bộ, snapshot 06/12/2026, các cơ quan công bố.
  - Lưu ý: "Kết quả chưa tìm thấy không xác nhận sản phẩm an toàn…".
- **Câu nói gợi ý:** "RecallLens giúp người mua kiểm tra một hộp sữa hay thực phẩm chức năng có nằm trong thông báo thu hồi hay không, dựa trên tên **và số lô** in trên bao bì. Dữ liệu được thu thập đến ngày 6/12, và app luôn nói rõ giới hạn đó."

### 0:20–0:50 · Ca 1: MATCHED (trùng lô)

- **Thao tác:**
  1. Vào **Tra cứu**.
  2. Nhập tên `Nestlé NAN OPTIPRO PLUS 2 800g` và số lô `51700017C2`.
  3. Chỉ ra rằng 3 ô xác nhận đang **chưa tick**, rồi tick cả 3.
  4. Bấm **Đối chiếu**.
- **Kết quả mong đợi:**
  - Thẻ đỏ "Khớp hồ sơ thu hồi" với lý do "Tên, số lô và phạm vi đã xác nhận trùng hồ sơ thu hồi."
  - Hồ sơ VN-B015, cơ quan Ủy ban Cạnh tranh Quốc gia, có nút "Mở văn bản nguồn".
- **Câu nói gợi ý:** "App không tự tick thay người dùng. Chỉ khi người dùng xác nhận tên, số lô và phạm vi khớp với bao bì thì mới kết luận trùng, và luôn kèm văn bản nguồn để tự kiểm tra."

### 0:50–1:10 · Ca 2: NOT_MATCHED (cùng tên, khác lô)

- **Thao tác:**
  1. Bấm **Tra cứu mới**.
  2. Nhập cùng tên với ca 1, số lô `60010017A1`, tick cả 3.
  3. Bấm **Đối chiếu**.
- **Kết quả mong đợi:**
  - Thẻ "Chưa thấy trong dữ liệu đã thu thập" với lý do "Tên có trong dữ liệu nhưng số lô đã xác nhận không thuộc các lô được công bố…".
  - Có dòng lưu ý về snapshot.
- **Câu nói gợi ý:** "Cùng sản phẩm nhưng khác lô thì không bị gộp vào thu hồi. Đây là lý do app so theo lô chứ không chỉ theo tên. Và app nói 'chưa tìm thấy', không bao giờ nói 'an toàn'."

### 1:10–1:45 · Ca 3a: UNCERTAIN (mã gần giống), chọn lại mã

- **Thao tác:**
  1. Tra cứu mới. Nhập tên `Michi viên khớp 1500 Extra` và số lô `O725` (gõ **chữ O**, như OCR hay đọc nhầm).
  2. Tick tên và lô, rồi bấm **Đối chiếu**.
  3. Trên trang kết quả, bấm **Chọn mã lô đúng**.
  4. Trong câu hỏi "Mã lô trên hộp là O725 hay 0725?", bấm nút `0725`.
  5. Ô số lô được điền và trang cuộn tới ô "đối chiếu số lô", ô này **vẫn chưa tick**.
  6. Tick tên, lô và phạm vi, rồi bấm **Đối chiếu**.
- **Kết quả mong đợi:**
  - Lần đầu: thẻ vàng "Cần xác minh" với lý do "Có hồ sơ gần giống…". Có danh sách hồ sơ gần giống VN-VP002 và VN-VP032 (lô 0725, 402/ATTP-SP; 403/ATTP-SP).
  - Trong câu hỏi chọn mã, ký tự khác nhau (`O` và `0`) được tô nổi. Mỗi nút ghi kèm tên, quy cách và số văn bản. Có nút "Không có mã nào khớp, nhập tay".
  - Lần hai: **MATCHED**, hồ sơ VN-VP002.
- **Câu nói gợi ý:** "OCR rất hay nhầm chữ O với số 0. App không tự sửa mà hỏi lại người dùng bằng một câu cụ thể, tô đúng ký tự khác nhau. Chọn xong vẫn phải tự tick xác nhận, app không tự gửi."

### 1:45–2:10 · Ca 3b và 3c: UNCERTAIN (thiếu lô, hồ sơ cần rà soát)

- **Thao tác (3b):**
  1. Tra cứu mới, nhập tên NAN như ca 1 và để trống số lô.
  2. Tick tên và phạm vi, rồi bấm **Đối chiếu**.
- **Kết quả mong đợi (3b):** UNCERTAIN "Chưa có số lô." Mục "Cần kiểm tra" chỉ ra Số lô.
- **Thao tác (3c):**
  1. Tra cứu mới, nhập tên `BAVEGATO` và số lô `0625`.
  2. Tick cả 3, rồi bấm **Đối chiếu**.
- **Kết quả mong đợi (3c):** UNCERTAIN "Trùng hồ sơ đang được rà soát nguồn; chưa đủ căn cứ kết luận." (VN-VP028).
- **Câu nói gợi ý:** "Khi thiếu thông tin thì app nói thiếu gì. Với những hồ sơ mà nhóm dữ liệu còn thấy mâu thuẫn trong nguồn, ví dụ nhà sản xuất không khớp, app không dùng chúng làm căn cứ để kết luận."

### 2:10–2:30 · Ca 4: thu hồi toàn bộ sản phẩm

- **Thao tác:**
  1. Tra cứu mới, nhập tên `Thực phẩm bổ sung Sữa hạt dinh dưỡng QA Gold` và để trống số lô.
  2. Tick tên và phạm vi, rồi bấm **Đối chiếu**.
- **Kết quả mong đợi:**
  - MATCHED "Sản phẩm thuộc thông báo thu hồi toàn bộ (mọi lô)…".
  - Hồ sơ VN-S001, văn bản 519/TB-CCATVSTP, Chi cục ATVSTP Hà Nội.
  - Nếu chỉ tick tên thì kết quả là UNCERTAIN "cần xác nhận đúng sản phẩm và phạm vi áp dụng".
- **Câu nói gợi ý:** "Có thông báo thu hồi mọi lô. Khi đó không cần số lô, nhưng người dùng vẫn phải đọc phạm vi áp dụng trong văn bản, ví dụ địa bàn, rồi mới xác nhận."

### 2:30–3:00 · Danh mục thu hồi và kết thúc

- **Thao tác:**
  1. Vào **Danh mục** và tìm `0725`.
  2. Mở **Bộ lọc → Nhóm dữ liệu → Cần rà soát**, rồi mở một hồ sơ, ví dụ VN-VP028.
- **Kết quả mong đợi:**
  - Kết quả giữ nguyên số 0 đầu (`0725`) và hiện số hồ sơ tìm thấy. Trên điện thoại kết quả là thẻ, trên máy tính là bảng.
  - Trang chi tiết có cảnh báo "Cần rà soát, không dùng làm căn cứ xác nhận", có văn bản nguồn và các hồ sơ cùng tên hoặc cùng mã lô.
- **Câu nói gợi ý:** "Mọi kết luận đều truy được về văn bản gốc. Người dùng có thể tự duyệt danh mục, và hồ sơ cần rà soát được đánh dấu rõ. Tóm lại, RecallLens trả lời 'khớp hồ sơ thu hồi', 'chưa thấy trong dữ liệu đã thu thập' hoặc 'cần xác minh', và luôn nói rõ vì sao."

## Phụ lục: demo bằng ảnh (tùy chọn)

Chỉ dùng khi máy demo đã cài `rapidocr` và `onnxruntime`. Nếu chưa cài, trang upload báo "Lỗi kỹ thuật" (ERROR) chứ không trả về "chưa tìm thấy". Nên chuẩn bị sẵn 2 ảnh: một mặt trước có tên và một mặt đáy có số lô.

1. **Quét ảnh:** chọn ảnh mặt trước, rồi bấm **Nhận dạng và kiểm tra**.
   - Trang xác minh hiện ảnh với khung màu theo vai trò: tên, số lô, NSX, HSD, quy cách.
   - Có thời gian OCR (giây) và gợi ý cho từng trường còn thiếu, ví dụ "số lô thường in ở đáy lon…".
2. Chạm vào một khung hoặc một dòng chữ, rồi chọn "Số lô" để điền vào ô số lô. Ô xác nhận không tự tick.
3. **Chụp thêm mặt có số lô:** thêm ảnh mặt đáy (tối đa 4 ảnh tổng cộng).
   - Chỉ ảnh mới được OCR.
   - Các trường được trích lại từ toàn bộ dòng chữ.
   - Giá trị người dùng đã sửa được giữ nguyên.
4. Tick xác nhận, rồi bấm **Đối chiếu**.

**Câu nói gợi ý:** "Ảnh chỉ được giữ tạm vài phút trên máy chủ, chỉ phiên của bạn xem được, rồi tự xóa."
