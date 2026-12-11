# Thiết kế hệ thống RecallLens

Bản đối chiếu ngày 11/12/2026. Hai cuộc thi DSC và SSIIC dùng chung ứng dụng Django. Khách tra cứu sản phẩm qua trình duyệt. Quản trị viên duy trì hồ sơ có nguồn. Giám khảo có thể xem lại số liệu nghiên cứu trên cùng ứng dụng.

## Kiến trúc modular monolith

Một tiến trình ứng dụng định tuyến và kết xuất HTML phía máy chủ. Các app chia sẻ cấu hình Django. Engine Python độc lập với Django. SQLite lưu dữ liệu nghiệp vụ, phiên làm việc và quyền quản trị. Bootstrap, font chữ và Chart.js phục vụ cục bộ.

```mermaid
flowchart TD
    Browser[Trình duyệt] --> URLs[Django URLconf]
    URLs --> Scanner[scanner]
    URLs --> Admin[Django Admin]
    URLs --> Research[research]
    Scanner --> Client[engine_client]
    Scanner --> Repo[recalls.repository]
    Client --> Engine[OCR và đối sánh]
    Client --> Repo
    Admin --> ORM[recalls.models]
    Repo --> ORM
    Import[import_recalls] --> ORM
    ORM --> DB[(SQLite)]
    Research --> Published[CSV snapshot và artifacts]
```

| Thành phần hiện có | Trách nhiệm và ranh giới |
| --- | --- |
| `app/config` | Mount scanner tại gốc, research tại `/research/`, Django Admin tại `/admin/`. Cấu hình engine, nguồn dữ liệu và thư mục qua biến môi trường. |
| `app/scanner/views.py`, `forms.py`, `services.py` | Kiểm tra upload, lưu ảnh tạm, quản lý review theo session và TTL, tiếp nhận sửa trường. Tra cứu thủ công bỏ qua OCR. Danh mục dùng read service của recalls. |
| `engine_client.py` và `src/modeling/app_api.py` | Ranh giới gọi `extract_images` và `decide`. Engine thật đọc dataset từ repository hoặc bộ chuyển đổi CSV tùy cấu hình. Chế độ mock dùng fixture và banner riêng. |
| `app/recalls` | Import CSV, ORM, repository đọc snapshot có version, tác vụ quản trị và duyệt review. |
| `app/research` | Đọc CSV đã xử lý, bảng metrics, JSON và hình công bố. Trình bày benchmark và giới hạn cho cả hai cuộc thi. |

## A. Nhận diện từ ảnh

```mermaid
flowchart TD
    Upload[Chọn ảnh] --> Valid{Upload hợp lệ?}
    Valid -->|Không| Form[Hiển thị lỗi form]
    Valid -->|Có| OCR[Trích dòng OCR và trường]
    OCR -->|EngineError| Error[Hiển thị lỗi kỹ thuật]
    OCR --> Review[Đọc ảnh và trường gốc]
    Review -->|Thêm ảnh| OCR
    Review --> Verify[Sửa và xác nhận trường]
    Verify --> Decide[Đối chiếu snapshot]
    Decide -->|EngineError| Error
    Decide -->|Quyết định| Result[Trạng thái và căn cứ]
```

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant V as Scanner
    participant C as Engine client
    participant E as Engine
    participant R as Repository
    U->>V: POST /scan/ với ảnh
    V->>C: extract_images
    C->>E: OCR và trích trường
    E-->>C: Dòng OCR và fields
    C-->>V: Kết quả trích xuất
    V-->>U: Chuyển tới review của session
    U->>V: POST sửa và xác nhận
    V->>C: load_dataset
    C->>R: load_recall_dataset khi dùng DB
    R-->>C: clean, review, supplement và version
    C-->>V: Dataset cho lần đối chiếu
    V->>C: decide với corrections và confirmations
    C->>E: Quyết định M2
    E-->>C: Decision có evidence hoặc candidates
    C-->>V: Kết quả đối chiếu
    V-->>U: Trang kết quả với nguồn và snapshot
```

Client và service giữ riêng văn bản OCR, giá trị sửa và cờ xác nhận. Thêm ảnh chạy lại bước trích xuất và xóa xác nhận cũ. Khi chỉ sửa trường, rematch dùng lại kết quả trích xuất. Kết quả gồm MATCHED, NOT_MATCHED hoặc UNCERTAIN. Mã gần chỉ gợi ý ứng viên. Dòng review và phạm vi có điều kiện yêu cầu xác minh. Ảnh lỗi, OCR hỏng hoặc kho rỗng đi vào luồng EngineError. Mỗi POST được bảo vệ bằng CSRF. Scanner kiểm tra phiên sở hữu review trước khi cấp ảnh, nhận sửa hoặc hiển thị kết quả. Thư mục ảnh tạm được thu dọn theo TTL.

## B. Quản trị hồ sơ thu hồi

```mermaid
flowchart TD
    Login[Đăng nhập Admin] --> Perm{Có quyền thao tác?}
    Perm -->|Không| Deny[Từ chối]
    Perm -->|Có| Edit[Sửa bản ghi hoặc chọn duyệt]
    Edit --> Check{Đạt quy tắc nghiệp vụ?}
    Check -->|Không| Issue[Hiển thị lỗi]
    Check -->|Có| Write[Ghi trong transaction]
    Write --> Changed{Dữ liệu đối sánh đổi?}
    Changed -->|Có| Version[Tăng phiên bản dataset]
    Changed -->|Không| Done[Kết thúc]
    Version --> Done
```

```mermaid
sequenceDiagram
    actor A as Quản trị viên
    participant M as RecallRecordAdmin
    participant S as Dịch vụ recalls
    participant D as SQLite
    A->>M: Chọn duyệt review đưa vào clean
    M->>M: Kiểm tra quyền change và approve
    M->>S: approve_review_record
    S->>S: Kiểm tra điều kiện chuyển nhóm
    alt Đạt điều kiện
        S->>D: Lưu dòng đã duyệt
        M->>D: Tăng DatasetState trong transaction
        M-->>A: Danh sách bản ghi đã duyệt
    else Còn lỗi
        M-->>A: Lý do từ chối từng dòng
    end
```

Import là lệnh quản trị `python app/manage.py import_recalls`. Importer lập kế hoạch từ ba CSV, kiểm khóa và các trường dẫn xuất. `--dry-run` trả thống kê trước khi ghi. Import thật dùng record_id để upsert, giữ dữ liệu chuỗi, ghi ImportRun và cập nhật version khi dữ liệu đổi. Lỗi nghiêm trọng làm hủy lần ghi, lỗi mềm được ghi theo dòng. Admin đọc ImportRun và DatasetState. Hành động duyệt cần đồng thời hai quyền `recalls.change_recallrecord` và `recalls.approve_recallrecord`.

## C. Nghiên cứu

```mermaid
flowchart TD
    Nav[Chọn trang Research] --> Source{Nguồn cần hiển thị}
    Source -->|Cơ cấu| Counts[Đếm dòng ba CSV]
    Source -->|Đánh giá| Metrics[Đọc metrics đã công bố]
    Source -->|EDA| Figures[Liệt kê hình theo nhóm]
    Counts --> Render[Kết xuất template]
    Metrics --> Render
    Figures --> Render
    Render -->|Có nguồn| Show[Bảng hoặc hình và chú thích]
    Render -->|Thiếu hoặc lỗi| Missing[Thông báo tại mục liên quan]
```

```mermaid
sequenceDiagram
    actor G as Giám khảo
    participant V as Research view
    participant F as Tệp nguồn
    G->>V: GET /research/evaluation/
    V->>F: Đọc protocol, summary, bảng kịch bản và lỗi
    F-->>V: Dữ liệu hoặc trạng thái thiếu hay lỗi
    V-->>G: HTML có mẫu số, Chart.js cục bộ và giới hạn
    opt Xem hình trên trang EDA
        G->>V: GET /research/figure/ với tên hình
        V->>F: Kiểm tra đường dẫn, định dạng và nội dung
        V-->>G: Ảnh hợp lệ hoặc HTTP 404
    end
```

Bốn trang Research công khai dùng snapshot ngày 06/12/2026, độc lập với các lần chỉnh sửa ORM sau đó. Các trường hợp UNCERTAIN trong benchmark được tính riêng theo nhãn. Mini E2E chờ T2.08. Không có bước chạy lại thí nghiệm trong request.

## ERD từ app/recalls/models.py

```mermaid
erDiagram
    Product ||--o{ RecallRecord : "sản phẩm"
    RecallNotice ||--o{ RecallRecord : "văn bản"
    Product {
        int id PK
        string product_key
        string manufacturer_key
        string package_key
    }
    RecallNotice {
        int id PK
        string recall_id UK
        string document_number
    }
    RecallRecord {
        int id PK
        string record_id UK
        int product_id FK
        int notice_id FK
        string batch_number
        string source_group
        string review_status
        boolean is_active
        int version
    }
    ImportRun {
        int id PK
        string status
        json counts
        json errors
        int version_before
        int version_after
    }
    DatasetState {
        int id PK
        string snapshot_label
        int version
    }
```

Khóa duy nhất của Product gồm product_key, manufacturer_key và package_key. Hai khóa ngoại trên RecallRecord dùng PROTECT. ImportRun lưu giá trị version trước và sau dưới dạng số. DatasetState dùng một dòng pk=1. Toàn bộ 62 cột snapshot được lưu dưới dạng văn bản trong RecallRecord. Chi tiết cột và quy tắc import ở [DATA_SCHEMA.md](DATA_SCHEMA.md).

## Khung báo cáo ngắn SSIIC

1. **Bài toán.** Trình bày một trường hợp cùng tên nhưng khác lô và vai trò của văn bản thu hồi.
2. **Yêu cầu.** Nêu ba trạng thái, xác nhận trường, truy nguyên nguồn, quyền quản trị và riêng tư theo [REQUIREMENTS.md](REQUIREMENTS.md).
3. **Thiết kế.** Dùng sơ đồ kiến trúc, ba luồng và ERD phía trên. Đối chiếu phiên bản hợp đồng tại [APP_INTEGRATION.md](APP_INTEGRATION.md).
4. **Giải pháp AI.** Mô tả RapidOCR tiền huấn luyện, trích xuất trường và sự khác nhau giữa M0, M1, M2. Minh họa một ca cần xác minh.
5. **Triển khai và giao diện.** Trình bày scan → review → kết quả có nguồn, sau đó mở Research xem snapshot và benchmark.
6. **Kiểm thử.** Báo lệnh pytest, môi trường và kết quả thực tế trong PLAN. Tách benchmark văn bản, OCR smoke và mini-test ảnh thật. Chờ T2.08 để điền cỡ mẫu, kết quả theo trường, thời gian cold/warm và ca lỗi.
7. **Giới hạn.** Phạm vi thu thập thiên lệch, mã lô trùng, nhãn ngày thiếu, tập ảnh thiếu ground truth lô. Tỷ lệ benchmark phụ thuộc kịch bản thiết kế.
8. **Hướng phát triển.** Kiểm tra nhãn ảnh độc lập và bổ sung ca thực tế trước khi đánh giá mức khái quát hóa.
