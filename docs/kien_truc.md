# Kiến trúc và sơ đồ SCEMS

Tài liệu này mô tả kiến trúc đang có trong source code. Các thành phần chưa
triển khai như LLM cục bộ, agent và scheduler không được vẽ như chức năng đã
hoàn thành.

## 1. Kiến trúc tổng thể

```mermaid
flowchart LR
    U[Người vận hành / Người đánh giá]
    W[Dashboard HTML/CSS/JS\nweb/]
    API[FastAPI\napp/main.py]
    Q[Query modules\nenergy / occupancy / waste / alerts]
    R[Weekly report\napp/reports.py]
    D[Detection + evaluator\napp/detection/]
    DB[(SQLite\ndata/scems.db)]
    DATA[Dataset V1.0\nCSV + Data Card]

    U --> W
    W -->|HTTP GET/PATCH/POST| API
    API --> Q
    API --> R
    API --> D
    Q --> DB
    R --> Q
    D --> DB
    D -. offline evaluation .-> DATA
    API -. OpenAPI .-> DOCS[/docs]
```

### Ranh giới trách nhiệm

| Thành phần | Trách nhiệm |
|---|---|
| `web/` | Hiển thị KPI, biểu đồ, bộ lọc, cảnh báo và báo cáo; không tự tính lại metric nghiệp vụ |
| `app/main.py` | HTTP routing, validation, status code và static serving |
| `app/queries/` | SQL và quy tắc truy vấn nghiệp vụ |
| `app/reports.py` | Ghép các kết quả query thành báo cáo tuần |
| `app/detection/` | Baseline, detection và đánh giá offline |
| `app/database/schema.sql` | Bảng, khóa, CHECK constraint, index và trigger |
| `data/scems.db` | Database vận hành cục bộ; không được reset bởi unit test |

## 2. ERD database vận hành

```mermaid
erDiagram
    BUILDINGS ||--o{ ROOMS : contains
    ROOMS ||--o{ SCHEDULES : has
    ROOMS ||--o{ SENSOR_READINGS : records
    ROOMS ||--o{ ALERTS : generates

    BUILDINGS {
        string building_id PK
        string building_name UK
    }

    ROOMS {
        string room_id PK
        string building_id FK
        int capacity
        float area_m2
        float ac_kw
        float light_kw
        float other_kw
        float base_kw
    }

    SCHEDULES {
        string room_id PK, FK
        datetime start_time PK
        datetime end_time
        int expected_students
    }

    SENSOR_READINGS {
        string room_id PK, FK
        datetime timestamp PK
        float power_kw
        float energy_kwh
        float temperature_c
        float outdoor_temp_c
        float humidity_pct
        int occupancy_count
        boolean scheduled
        boolean ac_on
        boolean light_on
        string sensor_status
    }

    ELECTRICITY_TARIFFS {
        string tariff_id PK
        string customer_type
        string voltage_band
        float min_kwh_inclusive
        float max_kwh_exclusive
        float price_vnd_kwh
        datetime effective_from
        boolean vat_included
        string usage
    }

    ALERTS {
        int alert_id PK
        string room_id FK
        string event_type
        datetime start_time
        datetime end_time
        string severity
        string description
        string status
        string detected_by
        datetime created_at
    }
```

### Ràng buộc quan trọng

- `rooms.building_id`, `schedules.room_id`, `sensor_readings.room_id` và
  `alerts.room_id` là khóa ngoại.
- Khóa ghép của `schedules` là `(room_id, start_time)`.
- Khóa ghép của `sensor_readings` là `(room_id, timestamp)`.
- `schedules.end_time > start_time`; lịch không được chồng lấn.
- `expected_students` không được vượt `rooms.capacity`.
- Công suất và năng lượng không âm; humidity nằm trong `[0, 100]`.
- Trạng thái cảnh báo chỉ nhận `OPEN`, `ACKNOWLEDGED`, `RESOLVED`.
- `electricity_tariffs` hiện là bảng kịch bản giá điện; giá phải được ghi nhãn
  mô phỏng nếu chưa xác minh theo hợp đồng thực tế.

## 3. Luồng truy vấn năng lượng

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Dashboard
    participant API as FastAPI
    participant Query as energy_queries
    participant DB as SQLite

    User->>UI: Chọn khoảng thời gian/tòa nhà
    UI->>API: GET /api/energy/summary
    API->>API: Kiểm tra start_time < end_time
    API->>Query: get_energy_summary(filters)
    Query->>DB: SELECT SUM/AVG/MAX/COUNT
    DB-->>Query: Kết quả tổng hợp
    Query-->>API: Metric contract
    API-->>UI: JSON 200
    UI-->>User: KPI và biểu đồ có đơn vị
```

## 4. Luồng phát hiện và đánh giá

```mermaid
flowchart TD
    S[Sensor readings hợp lệ] --> V{Kiểm tra schema/status}
    V -->|Không hợp lệ| X[Loại khỏi detection và ghi giới hạn]
    V -->|Hợp lệ| R1[AC_WASTE / LIGHT_WASTE]
    V -->|Hợp lệ| R2[AFTER_HOURS]
    V -->|Hợp lệ| B[Median/MAD baseline từ train]
    B --> R3[POWER_SPIKE]
    R1 --> G[Gộp mẫu liên tiếp theo phòng + event type]
    R2 --> G
    R3 --> G
    G --> E[Event detection]
    E --> A[API waste summary / alerts]
    E -. offline only .-> GT[Ground truth + evaluator]
    GT --> M[Precision / Recall / F1 / false alarms]
```

Ground truth chỉ dùng ở evaluator, không được dùng để tạo KPI vận hành. Kết
quả trên Dataset V1.0 phải gắn nhãn `[MÔ PHỎNG]`.

## 5. Vòng đời cảnh báo

```mermaid
stateDiagram-v2
    [*] --> OPEN: Detector/API tạo cảnh báo
    OPEN --> ACKNOWLEDGED: Người vận hành xác nhận
    ACKNOWLEDGED --> RESOLVED: Người vận hành xử lý xong
    RESOLVED --> [*]
```

Không cho phép quay lui trạng thái hoặc bỏ qua bước xác nhận. LLM/AI nếu được
bổ sung chỉ được đề xuất; thao tác ghi phải qua application code và xác nhận
của người có thẩm quyền.

## 6. Sơ đồ triển khai local

```mermaid
flowchart TB
    Browser[Chrome/Edge\nlocalhost] --> Uvicorn[Uvicorn\n127.0.0.1:8000]
    Uvicorn --> FastAPI[FastAPI application]
    FastAPI --> Static[StaticFiles /dashboard]
    FastAPI --> SQLite[(data/scems.db)]
    Test[pytest + temporary SQLite] -. isolated test .-> FastAPI
    Test -. never resets .-> SQLite
```

## 7. Cách render sơ đồ

GitHub render trực tiếp các khối Mermaid trong file Markdown. Khi cần chèn vào
Word/PDF, có thể mở file trên GitHub hoặc dùng Mermaid Live/mermaid-cli để
export từng sơ đồ thành SVG/PNG. Bản export phải giữ tiêu đề, chú thích nguồn
và nhãn `[MÔ PHỎNG]` đối với số liệu dataset.

## 8. Danh sách sơ đồ cần đưa vào bài nộp

- ERD database: bắt buộc, lấy từ schema thực tế.
- Kiến trúc tổng thể: bắt buộc, phân biệt UI, API, query, detection và DB.
- Sequence truy vấn năng lượng: nên có để chứng minh API chạy qua backend.
- Luồng detection/evaluation: bắt buộc với đề tài AI/anomaly detection.
- State diagram cảnh báo: nên có để chứng minh vòng đời và an toàn.
- Deployment diagram local: nên có cho hướng dẫn chạy và demo.

