# TV4 — User Flow và phạm vi prototype

## Người dùng mục tiêu (giả định giao diện)

- **Quản lý cơ sở:** xem danh mục tòa/phòng, tiêu thụ, cảnh báo và báo cáo khi các dịch vụ dữ liệu sẵn sàng.
- **Người vận hành:** tra cứu một tòa/phòng, xem telemetry và điều tra cảnh báo. MVP chỉ giám sát; không có luồng điều khiển thiết bị.
- **Người xem báo cáo:** xem xu hướng và ROI theo công thức đã được nhóm phê duyệt.

> Vai trò trên là giả định UX ban đầu, cần TV1/nhóm xác nhận trước nghiệm thu. Không có xác thực/permission model trong repository hiện tại.

## Luồng điều hướng

```text
Mở SCEMS
  ├─ Tải metadata danh mục từ CSV
  │    ├─ lỗi tải → thông báo lỗi, vẫn giữ khung giao diện
  │    └─ thành công → Tổng quan
  ├─ Tòa nhà → chọn tòa → xem danh sách phòng → chi tiết phòng
  ├─ Phòng học → lọc theo tòa / tìm mã → chi tiết phòng
  ├─ Năng lượng → chọn thời gian/đối tượng → biểu đồ chuỗi thời gian
  │    └─ prototype hiện tại: vùng biểu đồ trống, chờ sensor/API
  ├─ Cảnh báo → lọc / mở chi tiết → quy trình xử lý (chờ detection API)
  ├─ AI Assistant → hỏi → câu trả lời có trích dẫn (chờ TV3/RAG)
  ├─ Báo cáo tuần → chọn tuần → xem số liệu và nguồn (chờ API/KPI)
  └─ Hiệu quả & ROI → chọn kịch bản → xem đầu vào/kết quả (chờ TV1 duyệt)
```

## Bằng chứng và trạng thái luồng

| Luồng | Có thể thao tác hiện tại | Chưa hoàn thiện vì thiếu |
|---|---|---|
| Tổng quan | Xem số tòa/phòng và sức chứa từ CSV | Telemetry, API, chỉ số năng lượng |
| Tòa nhà | Chọn tòa, xem phòng và thuộc tính danh mục | API contract; xác nhận số liệu thực tế |
| Phòng | Lọc/tìm phòng, xem metadata và lịch mô phỏng | Telemetry trực tiếp; lịch vận hành thật |
| Năng lượng | Xem cấu trúc vùng biểu đồ và trường dữ liệu | Chuỗi sensor / REST API |
| Cảnh báo | Xem empty state và các chỉ số chưa có dữ liệu | Kết quả detection/alert từ TV3 |
| AI Chat | Xem trạng thái RAG không khả dụng | Endpoint, schema câu trả lời và citations |
| Báo cáo tuần | Xem khung báo cáo và nguồn cần có | KPI, định nghĩa kỳ, API và dữ liệu |
| ROI | Xem các đầu vào còn thiếu và cảnh báo giả định | Công thức/ownership TV1, tariff hợp đồng và baseline |

## Quy tắc nội dung dữ liệu

- Thông tin tòa/phòng/sức chứa/lịch lấy từ các CSV hiện có; sức chứa không phải số người hiện diện.
- Công suất thiết bị trong CSV là giả định mô phỏng, không phải khảo sát thực tế.
- Không hiển thị chuỗi chart, cảnh báo phát hiện, câu trả lời AI hoặc kết quả ROI nếu chưa có nguồn tương ứng.
- Hiện không có điều khiển thiết bị thật trong MVP; UI không cung cấp thao tác bật/tắt.
