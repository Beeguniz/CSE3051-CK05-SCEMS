# 1. SRS và đặc tả SCEMS

> Cập nhật bàn giao: API xác thực, token có thời hạn, MFA TOTP cho admin khi cấu hình, HTTPS/security headers và quy tắc loại bản ghi cảm biến lỗi khỏi KPI.

**Phiên bản:** 1.2  
**Ngày cập nhật:** 15/12/2026  
**Mã đề tài:** CK05 - Smart Campus Energy Management System  
**Trạng thái:** Bản hiện hành dùng cho nghiệm thu và bàn giao

## 1.1 Mục đích

SCEMS là hệ thống web hỗ trợ ra quyết định về năng lượng, hiện diện, lãng phí
và cảnh báo vận hành trong khuôn viên trường. Hệ thống sử dụng dữ liệu IoT mô
phỏng để tổng hợp chỉ số, phát hiện sự kiện bất thường, quản lý cảnh báo, tạo
báo cáo tuần và hỗ trợ người vận hành bằng AI cục bộ.

SCEMS chỉ có vai trò tư vấn. Hệ thống không tự động bật/tắt điều hòa, đèn hoặc
thiết bị điện vật lý.

## 1.2 Phạm vi hệ thống

### Trong phạm vi

- Dashboard theo dõi tòa nhà, phòng, năng lượng, hiện diện, lãng phí và cảnh báo.
- API FastAPI và tài liệu OpenAPI tại `/docs`.
- Phát hiện `AC_WASTE`, `LIGHT_WASTE`, `AFTER_HOURS`, `POWER_SPIKE`.
- Báo cáo tuần và automation có cơ chế idempotency.
- Ollama cục bộ, structured output và deterministic fallback.
- M7 retrieval, M8 safe agent và M9 detection/automation.
- Đăng nhập và phân quyền `viewer`, `operator`, `admin`.

### Ngoài phạm vi

- Thu nhận MQTT hoặc dữ liệu cảm biến thật.
- Nhận diện cá nhân, tên, MSSV, hình ảnh hoặc sinh trắc học.
- Tự động điều khiển thiết bị điện.
- Khẳng định mức tiết kiệm thực tế từ dữ liệu mô phỏng.
- Đưa tài liệu quản lý nhóm vào repository hoặc source ZIP.

Video demo, slide và bộ câu hỏi bảo vệ là tài sản nộp riêng, không commit vào
Pull Request mã nguồn.

## 1.3 Các bên liên quan và vai trò

| Bên liên quan | Nhu cầu |
|---|---|
| Người xem | Theo dõi dashboard và đọc các chỉ số hiện tại |
| Người vận hành | Kiểm tra bất thường, xem cảnh báo và xử lý theo quy trình |
| Quản trị viên | Quản lý quyền, cấu hình và thao tác quản trị |
| Người đánh giá | Kiểm tra dữ liệu, test, metric và bằng chứng nghiệm thu |

| Vai trò ứng dụng | Quyền |
|---|---|
| `viewer` | Chỉ xem dashboard, API GET, báo cáo và giải thích AI |
| `operator` | Quyền của viewer và xác nhận/giải quyết cảnh báo được phép |
| `admin` | Quyền của operator và cấu hình/quản trị hệ thống |

Người dùng `viewer` không được cập nhật trạng thái cảnh báo, đồng bộ detector
hoặc gọi thao tác dành cho operator/admin.

## 1.4 Các giả định và ràng buộc

- Backend dùng Python/FastAPI và SQLite; frontend là HTML/CSS/JavaScript tĩnh.
- Dataset V1.0 có 3 tòa nhà, 30 phòng, mẫu cảm biến theo chu kỳ 5 phút.
- Timestamp dùng ISO 8601, múi giờ UTC+7 và khoảng lọc `[start, end)`.
- `data/scems.db` là database vận hành; unit test không được reset hoặc ghi vào
  database này.
- Test dùng database tạm và không phụ thuộc Ollama.
- Khi dịch vụ AI không khả dụng, API phải trả fallback an toàn và nêu giới hạn.

## 1.5 Ca sử dụng chính

| Mã | Ca sử dụng | Kết quả mong đợi |
|---|---|---|
| UC-01 | Đăng nhập | Người dùng được cấp quyền đúng vai trò |
| UC-02 | Xem dashboard | KPI, biểu đồ, trạng thái loading/error hiển thị đúng |
| UC-03 | Lọc theo ngày/tòa nhà | Các truy vấn dùng cùng phạm vi lọc |
| UC-04 | Kiểm tra bất thường | Người vận hành xem được sự kiện và phòng liên quan |
| UC-05 | Quản lý cảnh báo | Cảnh báo đi qua `OPEN -> ACKNOWLEDGED -> RESOLVED` |
| UC-06 | Hỏi SCEMS AI | Câu trả lời dựa trên dữ liệu backend và có giới hạn |
| UC-07 | Tạo báo cáo tuần | Báo cáo lặp lại không tạo bản ghi trùng |
| UC-08 | Dùng agent an toàn | Read tool chạy theo allowlist; write tool cần xác nhận |

## 1.6 Yêu cầu chức năng

### FR-01 - Sức khỏe và truy cập

`GET /health` trả `{"status":"ok"}` khi ứng dụng hoạt động. `/` chuyển hướng
hoặc liên kết đến `/dashboard/`. Dashboard phải tải được HTML, CSS và JavaScript.

### FR-02 - Danh mục tòa nhà và phòng

API cung cấp:

- `GET /api/buildings`
- `GET /api/buildings/{building_id}`

Tòa nhà hoặc phòng không tồn tại phải trả HTTP 404, không trả về danh sách rỗng
gây hiểu nhầm.

### FR-03 - Phân tích năng lượng

API cung cấp `/api/energy/summary`, `/daily`, `/rooms` và `/buildings`. Kết quả
phải hỗ trợ tổng điện năng, công suất trung bình, công suất đỉnh, số mẫu và số
phòng được theo dõi khi phù hợp.

Tổng điện năng được tính bằng `SUM(energy_kwh)`. Không được cộng trực tiếp
`power_kw` để thay thế cho điện năng.

### FR-04 - Phân tích hiện diện

`GET /api/occupancy/summary` trả số mẫu theo lịch, mẫu hiện diện hợp lệ, hiện
diện thực tế/dự kiến, tỷ lệ sử dụng và điện năng trong thời gian có lịch.
Tỷ lệ sử dụng không được diễn giải thành nhận diện danh tính hoặc bằng chứng
lãng phí tự động.

### FR-05 - Phát hiện lãng phí và bất thường

| Loại | Quy tắc runtime | Thời lượng tối thiểu |
|---|---|---:|
| `AC_WASTE` | Điều hòa bật và occupancy bằng 0 | 10 phút |
| `LIGHT_WASTE` | Đèn bật và occupancy bằng 0 | 10 phút |
| `AFTER_HOURS` | Ngoài lịch, phòng trống, thiết bị bật trong 18:00-06:00 | 40 phút |
| `POWER_SPIKE` | Công suất vượt median cộng `6 * max(1.4826*MAD, 0.05)` | 5 phút |

Các mẫu liên tiếp được nhóm theo phòng và loại sự kiện. Kết quả gồm phòng,
loại sự kiện, thời gian bắt đầu/kết thúc, thời lượng, điện năng lãng phí ước
tính và giới hạn dữ liệu.

### FR-06 - Cảnh báo vận hành

Hệ thống cung cấp:

- `GET /api/alerts`
- `GET /api/alerts/{alert_id}`
- `GET /api/alerts/summary`
- `POST /api/alerts`
- `PATCH /api/alerts/{alert_id}/status`
- `PATCH /api/alerts/{alert_id}`

Vòng đời hợp lệ:

```text
OPEN -> ACKNOWLEDGED -> RESOLVED
```

Các detection AC/LIGHT/AFTER_HOURS chồng lấn cùng một sự cố phải được gộp thành
một **operational incident** duy nhất. Đây là chuẩn cảnh báo và KPI chính khi
nghiệm thu. Nhãn rule vẫn được lưu trong mô tả để truy vết.

### FR-07 - Báo cáo tuần và automation

`GET /api/reports/weekly` tổng hợp năng lượng, hiện diện, detection, cảnh báo và
phạm vi tòa nhà trong 7 ngày. `POST /api/automation/weekly-report` chạy job một
lần với idempotency key theo tuần và tòa nhà.

Job đã `COMPLETED` phải tái sử dụng báo cáo cũ; job `FAILED` phải được ghi log và
có thể retry; hai job trùng phạm vi không được chạy song song gây trùng dữ liệu.

### FR-08 - Dashboard

Dashboard phải hiển thị đơn vị, bộ lọc ngày/tòa nhà, số mẫu `n`, trạng thái
loading, empty, unavailable và error. Giá trị thiếu không được hiển thị như số
0 có ý nghĩa. Dữ liệu mô phỏng phải được gắn nhãn tương ứng.

### FR-09 - AI cục bộ và fallback

Assistant chỉ đọc dữ liệu do backend cung cấp và context được truy xuất từ
corpus dự án. Ollama có thể dùng cho chat, giải thích cảnh báo và tóm tắt tuần.
Output phải được kiểm tra cấu trúc trước khi hiển thị.

Khi Ollama tắt, timeout hoặc thiếu model, API phải trả deterministic fallback,
đồng thời công khai `status`, `source` và `limitations`. AI không được bịa số
liệu, bỏ qua phạm vi tòa nhà/phòng, điều khiển thiết bị hoặc ghi database khi
chưa có xác nhận.

### FR-10 - Retrieval, agent và truy vết

M7 dùng corpus tài liệu dự án để truy xuất context trước khi sinh câu trả lời.
M8 chỉ cho phép tool trong allowlist; write tool trả pending action và cần xác
nhận rõ ràng trong application code. Mọi tool call và thay đổi trạng thái phải
có audit log.

## 1.7 Yêu cầu phi chức năng

| Mã | Yêu cầu |
|---|---|
| NFR-01 | API, dashboard, báo cáo và evaluator dùng cùng metric contract |
| NFR-02 | SQL dùng parameter binding; input được validate; không lộ stack trace |
| NFR-03 | Không commit secret, `.env`, API key, password, `.venv` hoặc dữ liệu cá nhân |
| NFR-04 | CI chạy pytest trên Pull Request; `main` có review và required checks |
| NFR-05 | Dashboard vẫn hoạt động khi Ollama tắt |
| NFR-06 | README và hướng dẫn chạy được từ repository sạch trên Windows |
| NFR-07 | Query có bộ lọc hợp lệ phải phản hồi ổn định trên Dataset V1.0 |

## 1.8 Dữ liệu và bảo mật

Các bảng nghiệp vụ chính gồm `buildings`, `rooms`, `schedules`,
`sensor_readings`, `ground_truth_events`, `alerts`, `weekly_reports` và
`automation_runs`. Ground truth chỉ dùng cho đánh giá offline, không được dùng
để tạo KPI vận hành hoặc chọn ngưỡng sau khi xem test.

Dataset hiện tại chỉ lưu hiện diện theo phòng, không lưu danh tính cá nhân. Nếu
triển khai dữ liệu thật, phải xác định chủ sở hữu, quyền truy cập, thời hạn lưu,
quy trình sự cố và đánh giá fairness trước khi thu thập.

## 1.9 Quy ước HTTP

| Tình huống | Status |
|---|---:|
| Đọc/cập nhật thành công | 200 |
| Tạo mới thành công | 201 |
| Tham số hoặc body sai | 422 |
| Tài nguyên không tồn tại | 404 |
| Xung đột vòng đời hoặc job trùng | 409 |
| Lỗi ngoài dự kiến | 500, không lộ stack trace |

## 1.10 Tiêu chí nghiệm thu

- Dashboard và `/docs` chạy được từ repository sạch.
- `114 passed, 1 warning` với `.\.venv\Scripts\python.exe -m pytest -q`.
- Dataset audit đạt 25/25 checks.
- Operational incident là KPI cảnh báo duy nhất: locked test precision 81.63%,
  recall 100%, F1 89.89%, false alarms 0.30/phòng/tuần.
- Ollama có structured response; khi không khả dụng có fallback an toàn.
- Viewer không thể thực hiện thao tác của operator/admin.
- Weekly report idempotent và agent write cần confirmation.
- M10 video, slide và bộ câu hỏi được nộp riêng.

## 1.11 Tài liệu truy vết

Bản đặc tả này được đối chiếu với:

- `docs/02_kien_truc_ERD_API.md` - kiến trúc, ERD và API.
- `docs/03_dataset_va_chat_luong.md` - dataset và chất lượng.
- `docs/04_kiem_thu_va_danh_gia.md` - kiểm thử và KPI.
- `docs/05_AI_M7_M8_M9.md` - AI và các module mở rộng.
- `docs/06_governance_ROI_truy_vet.md` - governance, ROI và truy vết.

## 1.12 Xử lý lỗi cảm biến

Khi `sensor_status` khác `OK` (ví dụ `MISSING`, `INVALID`, `STALE` hoặc
`OCCUPANCY_FAULT`), hệ thống không được dùng `occupancy_count = 0` để suy ra
`AC_WASTE`, `LIGHT_WASTE` hoặc `AFTER_HOURS`. Các mẫu này được loại khỏi KPI
năng lượng/hiện diện và được gom thành sự kiện `SENSOR_FAULT` để người vận hành
kiểm tra cảm biến. Cảnh báo lỗi cảm biến có mức `HIGH`, không chứa ước tính
lãng phí và vẫn đi qua vòng đời `OPEN -> ACKNOWLEDGED -> RESOLVED`.
