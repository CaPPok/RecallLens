# Hướng dẫn quản trị dữ liệu thu hồi (Admin)

Chủ: Tây (TV3). Bản 1, 11/12/2026. Áp dụng cho mã từ migration `recalls.0003`.

Trang quản trị là Django Admin tại `/admin/`. Nó dùng để duy trì kho hồ sơ thu hồi mà bộ đối sánh đọc. Người dùng thường không cần tài khoản.

> **Quan trọng:** thay đổi trong Admin chỉ ảnh hưởng kết quả tra cứu khi web app chạy với `RECALLLENS_DATASET=db`. Với `RECALLLENS_DATASET=csv`, engine đọc thẳng `data/processed/*.csv` và bỏ qua CSDL.

## 1. Tài khoản và vai trò

Tạo tài khoản quản trị đầu tiên (repo không có mật khẩu mặc định):

```powershell
.\.venv\Scripts\python.exe app/manage.py createsuperuser
```

Superuser tạo các tài khoản còn lại: **Người dùng → Thêm**, đánh dấu **Trạng thái nhân viên** (staff), rồi gán **một** nhóm. `migrate` tự tạo và đặt lại quyền của ba nhóm:

| Nhóm | Xem dữ liệu, nhật ký, lần import | Thêm, sửa hồ sơ, sản phẩm, văn bản | Duyệt review → clean | Nhập CSV qua web | Xóa cứng |
| --- | --- | --- | --- | --- | --- |
| `DataEditor` | Có | Có | Không | Không | Không |
| `DataReviewer` | Có | Không | Có | Không | Không |
| `DataAdmin` | Có | Có | Có | Có | Không |
| Superuser | Có | Có | Có | Có | Có |

- Chỉ tài khoản đang hoạt động và có staff mới vào được `/admin/`. Khách vào `/admin/` bị chuyển tới trang đăng nhập.
- Quản lý tài khoản và nhóm chỉ dành cho superuser.
- Quy tắc bốn mắt: người đã tạo hoặc sửa một hồ sơ (kể cả qua đồng bộ từ sản phẩm hay văn bản) không được duyệt chính hồ sơ đó, kể cả khi là superuser. Cần một tài khoản khác, thường thuộc `DataReviewer`.
- Đổi quyền của nhóm bằng tay trong Admin sẽ bị `migrate` lần sau đặt lại. Muốn đổi lâu dài thì sửa `GROUP_CODENAMES` trong `app/recalls/apps.py`.

## 2. Hồ sơ thu hồi (Hồ sơ thu hồi → hồ sơ thu hồi)

- **Tìm:** theo `record_id`, tên sản phẩm, mã lô, số văn bản. **Lọc:** nhóm dữ liệu, trạng thái duyệt, đang hoạt động, phạm vi thu hồi.
- **Thêm mới:** hồ sơ theo lô mới luôn tạo ở nhóm `review` (`Cần duyệt`). Form không cho tạo thẳng ở `clean`, không cho chuyển nhóm khác sang `clean`, và không cho đặt tay trạng thái "Đã duyệt": hồ sơ chỉ vào `clean` qua thao tác duyệt (mục dưới).
- **Hai người cùng sửa:** nếu hồ sơ đã được người khác lưu sau khi bạn mở trang, lần lưu của bạn bị từ chối kèm thông báo. Mở lại hồ sơ để xem bản mới rồi sửa lại.
- **Sửa:** điền **Lý do thay đổi** (bắt buộc khi sửa). Khi lưu, hệ thống kiểm tra trường bắt buộc, `source_url` dạng http(s), mã lô với hồ sơ clean `SPECIFIC_BATCH`, ngày dạng `YYYY-MM-DD` và NSX không sau HSD. Sau đó nó tính lại các cột dẫn xuất (`product_key`, `batch_key`, ngày chuẩn hóa…). Mã lô luôn là chuỗi, giữ số 0 đầu.
- Sửa dữ liệu đối sánh thì `version` của hồ sơ và `DatasetState.version` tăng 1. Lần tra cứu kế tiếp dùng dữ liệu mới, không cần khởi động lại máy chủ.
- Sửa một hồ sơ **không** sửa sản phẩm hay văn bản dùng chung với hồ sơ khác. Muốn đổi cho mọi hồ sơ cùng sản phẩm hoặc văn bản, sửa ở mục 3.
- **Không xóa, hãy vô hiệu hóa:** chọn hồ sơ → thao tác **Vô hiệu hóa hồ sơ đã chọn**. Hồ sơ clean hoặc supplement bị vô hiệu hóa không còn được đối sánh. **Kích hoạt hồ sơ đã chọn** bỏ qua hồ sơ review chưa duyệt hoặc bị từ chối.
- **Xóa cứng:** chỉ superuser. Nhật ký giữ toàn bộ giá trị của hồ sơ bị xóa.

### Duyệt hồ sơ review vào clean

Hồ sơ nhóm review chỉ cho kết quả UNCERTAIN. Muốn nó cho được MATCHED:

1. Người sửa (DataEditor) bổ sung hoặc sửa thông tin theo văn bản gốc, ghi lý do.
2. Người duyệt (DataReviewer, khác người sửa) chọn hồ sơ → thao tác **Duyệt đưa vào clean**.
3. Hệ thống kiểm tra lại: phạm vi phải là `SPECIFIC_BATCH`, phải có mã lô, nguồn và ngày hợp lệ, hồ sơ chưa bị từ chối. Hồ sơ không đạt thì bị từ chối kèm lý do.

Không đổi nhóm review sang clean trực tiếp trên form được: form báo lỗi.

## 3. Sản phẩm và văn bản thu hồi

- **Sản phẩm:** tên, thương hiệu, nhóm, nhà sản xuất, quy cách. Khi lưu, mọi hồ sơ thuộc sản phẩm được cập nhật các trường đã đổi, tính lại cột dẫn xuất, tăng phiên bản, và mỗi hồ sơ có một dòng nhật ký "Đồng bộ". Đổi tên, nhà sản xuất hoặc quy cách thành định danh của một sản phẩm khác sẽ bị từ chối. Hệ thống không tự gộp.
- **Văn bản thu hồi:** số văn bản, cơ quan, ngày, loại, `source_url`. Các trường này được đồng bộ xuống hồ sơ giống như sản phẩm. `recall_id` chỉ đọc sau khi tạo.
- Không xóa được sản phẩm hay văn bản còn hồ sơ tham chiếu.

## 4. Nhập CSV

### Qua web (DataAdmin, superuser)

**Hồ sơ thu hồi → lần import → Nhập CSV**:

1. Chọn đủ ba tệp `recall_batch_clean.csv`, `recall_batch_review.csv`, `recall_supplement.csv` (62 cột, UTF-8, ≤ 5 MB mỗi tệp) → **Kiểm tra và xem trước**. Chưa có gì được ghi.
2. Trang xem trước hiện số dòng theo tệp, các dòng bị bỏ qua kèm lý do, và số hồ sơ sẽ tạo mới, cập nhật, không đổi hoặc xung đột nhóm.
3. Ghi **Lý do nhập**, giữ **Sao lưu CSDL trước khi ghi** → **Xác nhận nhập vào CSDL**. Hoặc **Hủy** để xóa tệp tạm.

Tệp tải lên lưu tạm theo từng phiên và bị xóa sau khi xác nhận, hủy, hoặc sau `RECALLLENS_UPLOAD_TTL_MIN` phút. Nếu dữ liệu đổi giữa lúc xem trước và lúc xác nhận, lần nhập bị từ chối và phải xem trước lại.

### Qua dòng lệnh

```powershell
.\.venv\Scripts\python.exe app/manage.py import_recalls --dry-run
.\.venv\Scripts\python.exe app/manage.py import_recalls --backup
```

Cả hai cách dùng chung bộ kiểm tra:
- Hồ sơ được cập nhật theo `record_id`; hồ sơ không có trong tệp được giữ nguyên.
- Dòng trùng hoặc lỗi bị bỏ qua.
- Hồ sơ không bao giờ bị chuyển nhóm khi nhập.
- Lỗi nghiêm trọng làm hoàn tác toàn bộ lần nhập.

Mỗi lần nhập có một dòng ở **lần import** (chỉ đọc) và một dòng nhật ký.

## 5. Nhật ký thay đổi

**Hồ sơ thu hồi → nhật ký thay đổi** ghi mọi thao tác: tạo, sửa, xóa, kích hoạt, vô hiệu hóa, duyệt, đồng bộ, nhập, khôi phục. Mỗi dòng có người thao tác, thời gian, lý do, phiên bản dữ liệu sau thao tác, và giá trị **trước** và **sau** của các trường đã đổi (tạo và xóa lưu đủ mọi trường).

- **Lưu giữ:** nhật ký không sửa hay xóa được trong Admin, kể cả superuser, và được giữ vô thời hạn trong CSDL. Sao lưu CSDL là cách lưu trữ dài hạn.
- **Hoàn tác:** chưa có nút hoàn tác tự động. Với một thay đổi nhỏ, mở dòng nhật ký, sửa hồ sơ về giá trị ở cột **Trước**, và ghi lý do "Hoàn tác nhật ký #…". Với thay đổi lớn hoặc lần nhập sai, khôi phục từ bản sao lưu (mục 6).
- Lịch sử có sẵn của Django (nút **Lịch sử** trên từng hồ sơ) vẫn được ghi song song.

## 6. Sao lưu và khôi phục

```powershell
.\.venv\Scripts\python.exe app/manage.py backup_recalls backups\truoc-demo.sqlite3
.\.venv\Scripts\python.exe app/manage.py restore_recalls backups\truoc-demo.sqlite3 --yes
```

**`backup_recalls`:**
- Tạo bản sao nhất quán và kiểm tra `PRAGMA integrity_check`.
- Không ghi đè tệp đã có.

**`restore_recalls`:**
1. Kiểm tra bản sao lưu: toàn vẹn, và có cùng danh sách migration với CSDL hiện tại.
2. Tự sao lưu CSDL hiện tại vào `RECALLLENS_BACKUP_DIR` trước khi ghi.
3. Chép bản sao lưu vào, kiểm tra toàn vẹn lần nữa.
4. Đặt phiên bản dữ liệu cao hơn cả bản cũ lẫn bản khôi phục, để mọi bộ nhớ đệm nạp lại.
5. Ghi nhật ký "Khôi phục CSDL" và in số hồ sơ hiển thị cho đối sánh theo nhóm.

Lưu ý:
- Khôi phục thay **toàn bộ** CSDL, gồm tài khoản, phiên đăng nhập và nhật ký. Những gì làm sau thời điểm sao lưu chỉ còn trong bản sao lưu an toàn ở bước 2.
- Khởi động lại máy chủ web sau khi khôi phục.
- Kiểm tra lại: tra cứu một hồ sơ clean đã biết ở `/lookup/` với đủ ba xác nhận. Kết quả phải là MATCHED.
- Kiểm thử tự động: `tests/recalls/test_restore.py`.

## 7. Ngoài phạm vi hiện tại

- Giao diện quản trị riêng của RecallLens: hiện dùng Django Admin.
- Thu thập tự động văn bản thu hồi mới và quy trình xác minh nguồn trước khi đưa vào dữ liệu vận hành.
- Nút hoàn tác tự động từ nhật ký; chính sách xóa nhật ký sau một thời hạn.
