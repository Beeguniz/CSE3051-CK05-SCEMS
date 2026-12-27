# 2. Kiến trúc, ERD và API

> Cập nhật bàn giao: bổ sung login/logout/me, thu hồi token, MFA TOTP, HTTPS và confirmation gate cho mọi thao tác ghi từ AI/agent.

**Phiên bản:** 1.2
**Ngày cập nhật:** 15/12/2026
**Trạng thái:** Bản hiện hành dùng cho nghiệm thu

## 2.1 Kiến trúc tổng thể

SCEMS gồm dashboard, API nghiệp vụ, lớp truy vấn, detector/automation và trợ lý AI.
Frontend không truy cập trực tiếp database; mọi dữ liệu đi qua API để thống nhất
validation, phân quyền và response contract.

![Sơ đồ kiến trúc tổng thể](scems_architecture_overview.png)

Backend phục vụ tại `127.0.0.1:8000`; dashboard tại `/dashboard/` và tài liệu
OpenAPI tại `/docs`.

## 2.2 Các thành phần

| Thành phần | Trách nhiệm | Thư mục chính |
|---|---|---|
| Dashboard | Bộ lọc, KPI, biểu đồ, chatbot và trạng thái UI | `web/` |
| API | HTTP routes, validation, auth và response contract | `app/main.py` |
| Query layer | Truy vấn năng lượng, hiện diện, waste, alert | `app/queries/` |
| Detector | Nhận diện waste và power anomaly | `app/detection/`, `app/queries/waste_queries.py` |
| Automation | Báo cáo tuần, retry và idempotency | `app/automation/`, `scripts/` |
| Local AI | Ollama, structured output và fallback | `app/llm.py`, `app/assistant.py` |
| Retrieval | Tìm context trong corpus tài liệu dự án | `app/rag.py` |
| Database | Schema và dữ liệu IoT mô phỏng | `data/`, `app/db.py` |

## 2.3 ERD và mô hình dữ liệu

![ERD mô hình dữ liệu](scems_erd.png)

Các bảng trong ERD bám theo `app/database/schema.sql`:

| Bảng | Vai trò | Khóa chính và liên kết |
|---|---|---|
| `buildings` | Danh mục tòa nhà | `building_id` |
| `rooms` | Phòng thuộc tòa nhà | `room_id`; FK `building_id` |
| `schedules` | Lịch học và expected occupancy | PK ghép `room_id + start_time`; FK `room_id` |
| `sensor_readings` | Mẫu năng lượng, thiết bị và hiện diện | PK ghép `room_id + timestamp`; FK `room_id` |
| `alerts` | Cảnh báo vận hành và vòng đời xử lý | `alert_id`; FK `room_id` |
| `weekly_reports` | Artifact báo cáo tuần | `report_id`; FK tùy chọn `building_id` |
| `automation_runs` | Log chạy automation | `run_id`; FK tùy chọn `report_id`; `idempotency_key` unique |
| `electricity_tariffs` | Kịch bản giá điện | `tariff_id`; bảng độc lập |
| `agent_tool_calls` | Audit các lần gọi tool của agent | `call_id`; bảng độc lập |

Quan hệ chính: một building có nhiều room; một room có nhiều schedule, sensor
reading và alert; một building có thể có nhiều weekly report; một weekly report
có thể có nhiều automation run. `electricity_tariffs` và `agent_tool_calls`
không có khóa ngoại tới các bảng nghiệp vụ.

Ground truth không phải bảng runtime trong schema hiện tại; nhãn đánh giá offline
được lưu ở artifact/dataset riêng. Runtime chỉ dùng `sensor_readings`,
`schedules`, `rooms`, `buildings` và các bảng nghiệp vụ cần thiết.

## 2.4 Luồng xử lý detection và cảnh báo

1. Đọc mẫu sensor hợp lệ theo khoảng thời gian và phạm vi tòa nhà/phòng.
2. Áp dụng các rule `AC_WASTE`, `LIGHT_WASTE`, `AFTER_HOURS`, `POWER_SPIKE`.
3. Nhóm các mẫu liên tiếp theo phòng và loại sự kiện.
4. Gộp các sự kiện chồng lấn thành một operational incident.
5. Đồng bộ alert bằng thao tác explicit và idempotent.
6. Người vận hành xử lý theo vòng đời `OPEN -> ACKNOWLEDGED -> RESOLVED`.

Hệ thống không tự động điều khiển thiết bị điện. AI chỉ cung cấp giải thích và
khuyến nghị; thao tác ghi phải qua quyền và bước xác nhận của ứng dụng.

## 2.5 API chính

| Nhóm | Endpoint |
|---|---|
| Health | `GET /health` |
| Buildings | `GET /api/buildings`, `GET /api/buildings/{building_id}` |
| Energy | `GET /api/energy/summary`, `/daily`, `/rooms`, `/buildings` |
| Occupancy | `GET /api/occupancy/summary` |
| Waste | `GET /api/waste/events`, `/summary`, `/rooms`, `/buildings` |
| Alerts | `GET /api/alerts`, `/api/alerts/{id}`, `/summary`, POST/PATCH |
| Weekly report | `GET /api/reports/weekly` |
| Automation | `POST /api/automation/weekly-report` |
| Assistant | `POST /api/assistant/chat`, `/weekly-summary`, `GET /status` |
| Agent | `POST /api/agent/tool` với allowlist và confirmation |

HTTP 200 dùng cho đọc/cập nhật thành công, 201 cho tạo mới, 404 cho tài nguyên
không tồn tại, 409 cho xung đột vòng đời hoặc idempotency và 422 cho input sai.

## 2.6 Phân quyền và an toàn

- `viewer` chỉ được đọc dashboard, API GET, báo cáo và AI explanation.
- `operator` được xác nhận hoặc giải quyết cảnh báo theo quyền.
- `admin` được cấu hình và thực hiện thao tác quản trị.
- Agent chỉ gọi tool trong allowlist.
- SQL dùng parameter binding; test không ghi vào database production.

## 2.7 Tài liệu và minh chứng liên quan

- Dashboard: `docs/dashboard-fe01.png`.
- Luồng detection/evaluation: `docs/scems_detection_evaluation_flow.png`.
- Dataset và chất lượng: `docs/03_dataset_va_chat_luong.md`.
- Kiểm thử và đánh giá: `docs/04_kiem_thu_va_danh_gia.md`.
- AI và module mở rộng: `docs/05_AI_M7_M8_M9.md`.
