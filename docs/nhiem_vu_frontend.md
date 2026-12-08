# Nhiệm vụ cải thiện Frontend SCEMS

**Mã nhiệm vụ:** FE-01  
**Phụ trách:** Thành viên frontend được phân công  
**Branch đề xuất:** `feat/dashboard-complete`  
**Mục tiêu:** Hoàn thiện dashboard hiện tại để phục vụ demo và nghiệm thu cuối kỳ

## 1. Bối cảnh

Dự án đã có frontend tại thư mục `web/`, được FastAPI phục vụ ở:

```text
http://localhost:8000/dashboard/
```

Không tạo frontend thứ hai tại thư mục mới. Mọi cải tiến phải thực hiện trực
tiếp trên:

```text
web/index.html
web/app.js
web/styles.css
```

Backend và database hiện có phải được giữ tương thích.

## 2. Phạm vi chức năng

### 2.1. Building Monitoring

- Cho phép chọn tòa nhà.
- Hiển thị tổng điện năng, công suất và occupancy theo tòa nhà.
- Hiển thị số phòng đang được theo dõi.
- Không hiển thị `undefined`, `NaN` hoặc giá trị không có nguồn.

API sử dụng:

```text
GET /api/buildings
GET /api/energy/buildings
GET /api/occupancy/summary
```

### 2.2. Room Monitoring

- Thêm danh sách phòng theo tòa nhà.
- Hiển thị điện năng theo phòng.
- Hiển thị occupancy, nhiệt độ, AC và đèn nếu backend có dữ liệu.
- Hiển thị rõ đây là dữ liệu mô phỏng khi dùng Dataset V1.0.
- Có trạng thái phòng không có dữ liệu.

API sử dụng:

```text
GET /api/buildings/{building_id}
GET /api/energy/rooms
GET /api/occupancy/summary
```

### 2.3. Anomaly và waste

Hiển thị chi tiết các loại event:

- `AC_WASTE`
- `LIGHT_WASTE`
- `AFTER_HOURS`
- `POWER_SPIKE`

Mỗi loại nên hiển thị số event, thời lượng và năng lượng ước tính nếu có.
Phải phân biệt rõ:

- `RULE-BASED`: kết quả rule detector.
- `[MÔ PHỎNG]`: chạy trên Dataset V1.0.
- Alert vận hành: bản ghi trong bảng `alerts`.

API sử dụng:

```text
GET /api/waste/summary
GET /api/waste/events
GET /api/waste/rooms
```

### 2.4. Alert Management

- Hiển thị danh sách cảnh báo.
- Lọc theo `status` và `severity` nếu phù hợp.
- Cho phép xác nhận và giải quyết cảnh báo theo đúng vòng đời:

```text
OPEN -> ACKNOWLEDGED -> RESOLVED
```

- Hiển thị lỗi rõ ràng khi API trả lỗi.

API sử dụng:

```text
GET /api/alerts
GET /api/alerts/summary
PATCH /api/alerts/{alert_id}/status
```

### 2.5. Weekly Report và AI

- Giữ chức năng báo cáo tuần hiện tại.
- Có thể thêm nút gọi tóm tắt AI nếu không làm giao diện quá phức tạp.
- Hiển thị nguồn kết quả là `OLLAMA` hoặc `FALLBACK`.
- Hiển thị cảnh báo: AI chỉ hỗ trợ quyết định, không điều khiển thiết bị.

API sử dụng:

```text
GET /api/reports/weekly
POST /api/assistant/weekly-summary
```

Không tạo chatbot tự do hoặc chức năng điều khiển AC/đèn trong task này.

## 3. Yêu cầu giao diện

- Giữ phong cách SCEMS hiện tại.
- Responsive trên màn hình desktop và màn hình nhỏ.
- Có trạng thái `loading`, `empty`, `error` và `unavailable`.
- Dữ liệu phải lấy từ API thật; không hard-code số liệu nghiệp vụ.
- Hiển thị đơn vị đo và số mẫu `n` khi phù hợp.
- Trục biểu đồ bắt đầu từ 0 khi phù hợp.
- Nội dung mô phỏng phải được gắn nhãn rõ ràng.
- Không để lỗi JavaScript trong Console.

## 4. Không được làm

- Không tạo thư mục frontend mới thay thế `web/`.
- Không sửa schema hoặc query backend nếu chưa có lý do và test tương ứng.
- Không thêm dữ liệu giả để che lỗi API.
- Không đổi route `/dashboard/`.
- Không tạo chức năng tự động điều khiển thiết bị.
- Không commit `.env`, secret, `.venv`, database hoặc dữ liệu thật.

## 5. Tiêu chí nghiệm thu

- [ ] `/dashboard/` tải được sau khi chạy FastAPI.
- [ ] Không còn `undefined`, `NaN` hoặc lỗi JavaScript Console.
- [ ] Bộ lọc tòa nhà và khoảng thời gian hoạt động.
- [ ] Có màn hình hoặc panel chi tiết phòng.
- [ ] Có chi tiết anomaly/waste.
- [ ] Có alert lifecycle và xử lý lỗi API.
- [ ] Có loading/error/empty/unavailable state.
- [ ] Dữ liệu hiển thị lấy từ API thật.
- [ ] `node --check web/app.js` chạy thành công.
- [ ] `python -m pytest -q` không giảm số test pass hiện tại.
- [ ] Có ảnh chụp hoặc video demo trước khi mở PR.

## 6. Quy trình Git và Pull Request

```powershell
git switch main
git pull origin main
git switch -c feat/dashboard-complete
```

Trước khi commit:

```powershell
node --check web/app.js
python -m pytest -q
git diff --check
```

PR phải:

- Chỉ tập trung vào frontend.
- Có mô tả việc đã làm, lý do, bằng chứng và phần cần review.
- Có ảnh chụp dashboard sau khi cải thiện.
- Chờ CI xanh và ít nhất một thành viên approve.
- Không merge trực tiếp vào `main`.

## 7. Đầu ra cần bàn giao

- Commit trên branch `feat/dashboard-complete`.
- Pull Request hoàn chỉnh.
- Ảnh/video demo dashboard.
- Danh sách endpoint frontend đã sử dụng.
- Ghi chú giới hạn còn lại nếu chức năng nào chưa thể hoàn thành.
