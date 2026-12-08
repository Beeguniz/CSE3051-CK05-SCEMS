# Hướng dẫn sử dụng SCEMS

## Dashboard

Mở `/dashboard/`, chọn khoảng ngày và toà nhà rồi bấm **Áp dụng bộ lọc**.
Kiểm tra tổng điện năng, công suất trung bình/đỉnh, số phòng, biểu đồ ngày,
so sánh toà nhà, occupancy, sự kiện lãng phí và cảnh báo. Dấu `—`, trạng thái
empty hoặc unavailable nghĩa là chưa có dữ liệu, không phải số 0 đo được.

## API

Mở `/docs` để xem contract và thử endpoint. Với endpoint nhận ngày, dùng định
dạng ISO `YYYY-MM-DD`. Luôn kiểm tra HTTP status và đơn vị trong JSON; ghi lại
khoảng thời gian và toà nhà khi sử dụng số liệu trong báo cáo.

## Weekly report và AI

Gửi tuần bắt đầu hợp lệ tới `/api/assistant/weekly-summary` hoặc endpoint
report tương ứng. Response có `summary`, `findings`, `recommendations` và
`limitations`. `source=ollama` là model cục bộ; fallback là kết quả xác định.
Cả hai chỉ mang tính tư vấn và phải đối chiếu với metrics backend.

## Agent tools

Agent chỉ dùng công cụ trong allowlist. Thao tác đọc có thể thực hiện ngay;
thao tác cập nhật trạng thái alert phải gửi xác nhận rõ ràng. Nếu response là
`pending`, chưa có thay đổi dữ liệu nào xảy ra. Không coi agent là hệ thống
điều khiển thiết bị.

## Giới hạn

SCEMS hiện phục vụ dữ liệu mô phỏng/đã nạp, không phải telemetry real-time.
Precision/Recall/F1 là kết quả đánh giá offline; ROI là ước tính phụ thuộc giả
định chi phí và tỷ lệ false positive/false negative.
