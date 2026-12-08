# SRS - SCEMS

**Phiên bản:** 1.0-draft  
**Ngày:** 08/12/2026  
**Mã đề tài:** CK05 - Smart Campus Energy Management System  
**Trạng thái:** Tài liệu yêu cầu dùng để review trước khi đóng băng tính năng

## 1. Mục đích và phạm vi

SCEMS là hệ thống web hỗ trợ theo dõi năng lượng và tiện nghi phòng học từ
dữ liệu IoT mô phỏng. Hệ thống tổng hợp điện năng, công suất, lịch học và hiện
diện theo phòng; phát hiện dấu hiệu lãng phí/bất thường; quản lý cảnh báo; và
tạo báo cáo tuần để người vận hành ra quyết định.

Phiên bản cuối kỳ tập trung vào phân tích và khuyến nghị. Hệ thống không tự
điều khiển điều hòa, đèn hoặc thiết bị điện vật lý.

### 1.1. Mục tiêu nghiệm thu

- Người dùng mở được dashboard và xem dữ liệu theo tòa nhà, phòng và khoảng thời gian.
- API FastAPI có tài liệu tại `/docs`, trả HTTP status và lỗi có nghĩa.
- Chỉ số năng lượng, hiện diện và detection có định nghĩa thống nhất với
  `docs/chi_so.md`.
- Các kết quả phát hiện được gắn nhãn mô phỏng khi chạy trên Dataset V1.0.
- Hệ thống có test tự động, CI cho Pull Request và tài liệu tái lập.
- Mọi thao tác có khả năng thay đổi trạng thái cảnh báo phải qua kiểm tra đầu
  vào và được ghi nhận; không có thao tác điều khiển thiết bị.

### 1.2. Ngoài phạm vi

- Thu nhận MQTT từ phần cứng thật trong bản nộp hiện tại.
- Nhận diện cá nhân hoặc lưu tên, MSSV, hình ảnh người học.
- Tự động bật/tắt thiết bị điện.
- Khẳng định tiết kiệm điện thực tế ngoài campus từ dữ liệu mô phỏng.
- RAG hoặc chatbot có quyền ghi trực tiếp vào database.

## 2. Người dùng và vai trò

| Vai trò | Mục đích sử dụng | Quyền trong bản cuối kỳ |
|---|---|---|
| Người xem | Theo dõi tình trạng campus | Xem dashboard, API GET, báo cáo |
| Người vận hành | Kiểm tra bất thường và xử lý cảnh báo | Xem, xác nhận, giải quyết cảnh báo |
| Người đánh giá | Kiểm tra số liệu, test và bằng chứng | Chạy test, xem metric/evaluation |
| Quản trị nhóm | Quản lý source, PR và release | Quản lý GitHub, không mặc định có quyền dữ liệu người dùng |

## 3. Bối cảnh và giả định

- Dataset V1.0 là dữ liệu mô phỏng, seed 2026, 3 tòa nhà, 30 phòng, chu kỳ 5 phút.
- Timestamp dùng ISO 8601 và thống nhất timezone UTC+7; khoảng lọc dùng quy ước
  `[start_time, end_time)`.
- Backend dùng Python/FastAPI và SQLite; frontend hiện tại là HTML/CSS/JS được
  phục vụ tại `/dashboard/`.
- Database production không được reset hoặc ghi đè bởi unit test.
- Khi thiếu dataset baseline hoặc dịch vụ AI cục bộ, API phải có fallback an toàn
  và thông báo giới hạn thay vì tự tạo số liệu.

## 4. Yêu cầu chức năng

### FR-01 - Sức khỏe và truy cập hệ thống

Hệ thống phải cung cấp `GET /health` trả `{"status":"ok"}` khi ứng dụng
đang hoạt động. Truy cập `/` phải đưa người dùng tới dashboard.

**Nghiệm thu:** server khởi động được; `/health` trả 200; `/dashboard/` tải
được HTML/CSS/JS.

### FR-02 - Danh mục tòa nhà và phòng

Hệ thống phải hiển thị danh sách tòa nhà, chi tiết tòa nhà và các phòng thuộc
tòa nhà. Tòa nhà/phòng không tồn tại phải trả 404 thay vì danh sách rỗng gây
hiểu nhầm.

**API:** `GET /api/buildings`, `GET /api/buildings/{building_id}`.

### FR-03 - Phân tích năng lượng

Hệ thống phải cung cấp tổng điện năng, công suất trung bình, công suất đỉnh,
số mẫu và số phòng được theo dõi. Người dùng có thể lọc theo khoảng thời gian,
phòng hoặc tòa nhà khi endpoint hỗ trợ.

**API:**

- `GET /api/energy/summary`
- `GET /api/energy/daily`
- `GET /api/energy/rooms`
- `GET /api/energy/buildings`

`total_energy_kwh` phải tính từ `SUM(energy_kwh)`, không cộng trực tiếp
`power_kw`. Công thức và đơn vị phải khớp `docs/chi_so.md`.

### FR-04 - Phân tích hiện diện

Hệ thống phải báo số mẫu theo lịch, hiện diện thực tế/dự kiến, tỷ lệ sử dụng
phòng và điện năng trong thời gian có lịch. Tỷ lệ không được diễn giải là
nhận diện danh tính hoặc kết luận lãng phí tự động.

**API:** `GET /api/occupancy/summary`.

### FR-05 - Phát hiện lãng phí và bất thường

Hệ thống phải cung cấp các loại chỉ báo sau:

- `AC_WASTE`: điều hòa bật khi occupancy bằng 0.
- `LIGHT_WASTE`: đèn bật khi occupancy bằng 0.
- `AFTER_HOURS`: thiết bị bật ngoài lịch và phòng không có người.
- `POWER_SPIKE`: công suất vượt baseline median/MAD đã khóa.

Detection phải nhóm các mẫu liên tiếp thành event, tránh đếm trùng và trả
`event_type`, phòng, thời gian, mức tiêu thụ ước tính cùng trạng thái dữ liệu.

**API:** `GET /api/waste/events`, `GET /api/waste/summary`,
`GET /api/waste/rooms`, `GET /api/waste/buildings`.

Kết quả rule hit không được gọi là precision/recall AI nếu chưa chạy evaluator
trên ground truth và tập đánh giá độc lập.

### FR-06 - Quản lý cảnh báo

Hệ thống phải cho phép xem, tạo và cập nhật cảnh báo vận hành. Vòng đời hợp lệ:

```text
OPEN -> ACKNOWLEDGED -> RESOLVED
```

Không cho phép bỏ qua bước hoặc quay lui trạng thái. Cảnh báo phải liên kết
được với phòng hợp lệ và event type không rỗng.

**API:**

- `GET /api/alerts`
- `GET /api/alerts/{alert_id}`
- `GET /api/alerts/summary`
- `POST /api/alerts`
- `PATCH /api/alerts/{alert_id}/status`
- `PATCH /api/alerts/{alert_id}`

### FR-07 - Báo cáo tuần

Hệ thống phải tổng hợp báo cáo theo tuần gồm năng lượng, hiện diện, detection,
cảnh báo và phạm vi tòa nhà nếu có. Chạy lại cùng đầu vào phải cho kết quả
nhất quán; không được suy diễn tiết kiệm thực tế từ ground truth mô phỏng.

**API:** `GET /api/reports/weekly?week_start=...&building_id=...` để đọc báo cáo
và `POST /api/automation/weekly-report` để chạy job một lần an toàn.

Job phải có idempotency key theo kỳ và phạm vi tòa nhà. Chạy lại một job đã
`COMPLETED` chỉ trả báo cáo đã lưu, không tạo bản ghi mới. Job lỗi được ghi
`FAILED` và có thể retry; job đang chạy không được chạy song song lần thứ hai.

### FR-08 - Chỉ số và biểu đồ

Dashboard phải hiển thị đơn vị, khoảng thời gian, số mẫu `n` khi phù hợp và
trạng thái thiếu dữ liệu. Trục biểu đồ phải bắt đầu từ 0 khi phù hợp. Dữ liệu
mock phải gắn nhãn `[MÔ PHỎNG]` hoặc `[CẦN KIỂM CHỨNG]`.

### FR-09 - LLM cục bộ và fallback

Nếu bật tính năng LLM, hệ thống phải dùng Ollama hoặc mô hình cục bộ tương
đương để tóm tắt báo cáo/giải thích cảnh báo. Prompt phải có vai trò, nguồn
ngữ cảnh, định dạng đầu ra và ràng buộc. Temperature phải được ghi rõ lý do.

LLM chỉ đọc số liệu đã được backend cung cấp, không được tự bịa số đo và không
được gọi thao tác điều khiển thiết bị. Khi model không sẵn sàng, hệ thống trả
fallback xác định và vẫn giữ các lớp an toàn.

**API:** `POST /api/assistant/weekly-summary` và
`POST /api/assistant/alert-explanation`. Hai endpoint chỉ tạo nội dung hỗ trợ
đọc từ dữ liệu backend; không có quyền ghi database hoặc điều khiển thiết bị.

### FR-10 - Nhật ký và truy vết

Các thay đổi trạng thái cảnh báo, lần chạy báo cáo và lỗi quan trọng phải có
thông tin đủ để truy vết: thời điểm, đối tượng, thao tác, kết quả và lỗi nếu có.
Lịch sử job được lưu trong `automation_runs`; artifact báo cáo được lưu trong
`weekly_reports`.

## 5. Yêu cầu phi chức năng

### NFR-01 - Tính đúng và nhất quán

API, dashboard, báo cáo và evaluator phải dùng cùng metric contract. Query
vận hành không được đọc ground truth để tạo kết quả.

### NFR-02 - An toàn

- SQL phải dùng tham số, không nối chuỗi từ input người dùng.
- Không bật CORS `*` trong môi trường triển khai.
- Validate tham số và trả 400/404/409/422 phù hợp với lỗi.
- Không ghi secret, dữ liệu cá nhân hoặc database production vào test artifact.
- LLM không được điều khiển trực tiếp thiết bị.

### NFR-03 - Hiệu năng

Truy vấn dashboard với bộ lọc hợp lệ phải phản hồi ổn định trên Dataset V1.0.
Các truy vấn tổng hợp phải dùng index hiện có và cache chỉ được dùng khi có
cơ chế vô hiệu hóa sau khi database thay đổi.

### NFR-04 - Khả năng kiểm thử

Repository phải có tối thiểu 15 test nghiệp vụ, gồm test biên, dữ liệu sai,
ràng buộc database, API status và ít nhất một test có thể bác bỏ giả thuyết
hoặc kiểm tra đồng thời. CI phải chạy test cho Pull Request.

### NFR-05 - Khả năng tái lập

Lệnh cài đặt, chạy app, chạy test, kiểm tra dữ liệu và đánh giá detection phải
được ghi trong README/tài liệu triển khai. Dataset V1.0 và seed không được tự ý
tái sinh trong test thông thường.

### NFR-06 - Khả dụng và giao diện

Dashboard phải có trạng thái loading, empty, unavailable và error. Giao diện
phải dùng được ở màn hình desktop trình diễn và không trình bày dữ liệu thiếu
như số 0 có ý nghĩa.

## 6. Quy ước HTTP và lỗi

| Tình huống | Status |
|---|---:|
| Đọc thành công | 200 |
| Tạo cảnh báo thành công | 201 |
| Tham số sai hoặc khoảng thời gian sai | 422 |
| Tài nguyên/phòng/tòa nhà không tồn tại | 404 |
| Xung đột vòng đời hoặc ràng buộc nghiệp vụ | 409 |
| Lỗi ngoài dự kiến | 500, không lộ stack trace cho người dùng |

## 7. Mô hình dữ liệu tối thiểu

Các bảng nghiệp vụ gồm `buildings`, `rooms`, `schedules`, `sensor_readings`,
`electricity_tariffs` và `alerts`. Khóa ngoại phải được bật. Các ràng buộc
quan trọng gồm công suất/nhiệt độ/occupancy hợp lệ, lịch không chồng lấn,
occupancy không vượt sức chứa và trạng thái cảnh báo hợp lệ.

## 8. Bảo mật, riêng tư và quản trị

Dataset hiện chỉ lưu hiện diện theo phòng, không lưu danh tính cá nhân. Khi
triển khai dữ liệu thật, phải phê duyệt chủ sở hữu dữ liệu, thời hạn lưu,
quyền truy cập, quy trình sự cố và đánh giá công bằng trước khi bật thu thập.
Các khuyến nghị AI chỉ là hỗ trợ quyết định; người vận hành chịu trách nhiệm
đối với thao tác cuối cùng.

ROI phải tách rõ lợi ích mô phỏng và lợi ích thực tế, tính chi phí false
positive/false negative, chi phí triển khai/bảo trì và có tiêu chí dừng. Giá
điện trong Dataset V1.0 là giả định cho kịch bản nếu chưa được xác minh theo
hợp đồng thực tế.

## 9. Tiêu chí nghiệm thu cuối kỳ

- [ ] F1-F5 được chứng minh bằng demo và test.
- [ ] M1-M6 được chứng minh bằng source, tài liệu và bằng chứng tái lập.
- [ ] Có ít nhất ba thành phần trong M7-M10; đề xuất hiện tại là M8, M9, M10.
- [ ] `python -m pytest -q` chạy pass trên môi trường sạch.
- [ ] PR có CI xanh, review và main được bảo vệ.
- [ ] Dataset, Data Card, data quality, metric contract và evaluator có lệnh tái lập.
- [ ] Có governance/ROI, hướng dẫn triển khai, hướng dẫn sử dụng và khai báo AI.
- [ ] Demo không trình bày dữ liệu mô phỏng như số đo campus thực tế.

## 10. Các khoảng trống cần chốt trước release

| Khoảng trống | Tác động | Chủ sở hữu đề xuất |
|---|---|---|
| LLM cục bộ và fallback có bằng chứng | Thiếu M1 | TV phụ trách AI |
| Drift detector và đánh giá trên test khóa | Yếu M9 | TV phụ trách detection |
| Báo cáo tuần idempotent có run log | Yếu M9 | TV phụ trách automation |
| Governance, ROI và tiêu chí dừng | Thiếu M6 | TV1/nhóm trưởng |
| Agent có xác nhận thao tác ghi | Thiếu M8 | TV phụ trách agent |
| Video, slide và tài liệu người dùng | Thiếu M10/bàn giao | TV phụ trách trình bày |

Tài liệu này là hợp đồng yêu cầu. Mọi thay đổi sau khi đóng băng tính năng phải
được ghi trong PR, nêu lý do, ảnh hưởng và cập nhật ma trận truy vết.

## Phụ lục A - M8 Agent dùng công cụ

Agent chỉ được gọi tool trong allowlist. Read tool có thể chạy trực tiếp; write
tool phải trả pending action và chỉ được thực thi sau xác nhận rõ ràng trong
application code. Mọi lần gọi tool phải có log, giới hạn một tool mỗi request,
từ chối tool/tham số lạ và không có quyền điều khiển thiết bị vật lý.
