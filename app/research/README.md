# Research — T1.02

Khung Research dùng `research/base.html` kế thừa `app/templates/base.html` của
TV4, đặt `nav_active="research"`. Không sửa layout/static dùng chung hoặc URL gốc.

| URL | Tên route | Nguồn hiện được kiểm tra |
| --- | --- | --- |
| `/research/` | `research:index` | `metrics/recall/summary.json` |
| `/research/data-quality/` | `research:data_quality` | `metrics/recall/field_completeness.csv` |
| `/research/eda/` | `research:eda` | `figures/recall`, `figures/vifoodlabel` |
| `/research/evaluation/` | `research:evaluation` | `metrics/matching/summary.csv` |
| `/research/figure/<name>` | `research:figure` | Tên ảnh thực tế tương đối trong `figures/`, ví dụ `recall/01_example.png` nếu tồn tại |

Đường dẫn nguồn trong bảng tương đối với `settings.RECALLLENS_ARTIFACTS_DIR`
(đã có trong settings TV3, mặc định `artifacts/`). Đường dẫn tương đối trên UI
không tiết lộ đường dẫn tuyệt đối của máy chạy.

## Bộ đọc artifacts

`load_json(rel)`, `load_csv(rel)`, `list_files(subdir)` trả
`ArtifactResult(status, data, path, message)`:

- `ok`: JSON đã parse; CSV là `list[dict[str, str]]`; danh sách tệp là các
  đường dẫn POSIX tương đối với thư mục artifacts, sắp xếp và quét đệ quy.
- `missing`: tệp/thư mục chưa có hoặc thư mục rỗng; không tạo metrics thay thế.
- `invalid`: đường dẫn bị từ chối, thiếu quyền đọc hoặc định dạng lỗi. Không
  đưa exception đọc/parse lên view, không in nội dung tệp lỗi vào log.

CSV dùng `dtype=str`, `keep_default_na=False`: `0001`, `0725`, `O725`, `NA`,
`null` và ô rỗng giữ nguyên. JSON đọc UTF-8/BOM, từ chối NaN/Infinity.
Các hàm chỉ đọc; không ghi lại artifacts hoặc `data/processed`.

View hình kiểm tên trong danh sách tệp thật dưới `figures/`, kiểm đường dẫn
resolved không thoát thư mục, chỉ nhận PNG/JPEG/WebP được Pillow kiểm nội dung.
SVG, tệp hỏng, đường dẫn traversal và ảnh không có trong allowlist trả 404.
Response dùng đúng MIME và `X-Content-Type-Options: nosniff`.

## Phạm vi hiển thị

T1.02 hiển thị điều hướng và trạng thái nguồn, chưa trình bày số đếm/biểu đồ
hay bảng đánh giá. Khi thiếu/hỏng nguồn, các trang vẫn 200, hiện “Chưa có dữ
liệu”, lý do và đường dẫn tương đối. T1.04/T1.06 sẽ bổ sung nội dung đọc từ
nguồn đã kiểm chứng; không đưa số mẫu hoặc độ chính xác giả lên giao diện.
Banner mock và footer được kế thừa nguyên từ TV4.

Chart.js được lưu cục bộ ở `static/research/vendor/chartjs/`, kèm giấy phép và
nguồn trong README của vendor. Chưa tải JS vào các trang chỉ hiển thị trạng
thái nguồn; khi có biểu đồ mới dùng static này, không gọi CDN từ trình duyệt.

## Kiểm thử

Chạy từ gốc repo, dùng môi trường đã cài `requirements.txt`:

```powershell
.venv/Scripts/python.exe -m pytest tests/research -q
.venv/Scripts/python.exe -m pytest -q
```

Test dùng thư mục tạm cho artifacts, không đổi snapshot thật. Phủ bốn trang
thiếu nguồn, layout TV4/banner, nguồn hỏng, CSV giữ chuỗi, JSON không hợp lệ,
quyền đọc, traversal/đường dẫn Windows, đích resolved ra ngoài thư mục,
phục vụ PNG và từ chối SVG/ảnh giả. Test đích resolved mô phỏng hành vi symlink
để không yêu cầu quyền tạo symlink trên Windows.
