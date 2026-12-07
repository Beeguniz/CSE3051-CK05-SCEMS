# TV4 — UI Test / UX Review Report (prototype)

## Trạng thái

**Chưa chạy kiểm thử trình duyệt hoặc usability session.** Tệp này là checklist nghiệm thu và ghi nhận giới hạn hiện tại, không phải báo cáo đạt kiểm thử. Chưa có backend/API hoặc telemetry để kiểm tra các luồng tích hợp.

## Phạm vi rà soát theo thiết kế

| ID | Tiêu chí nghiệm thu | Trạng thái |
|---|---|---|
| UX-01 | Điều hướng tới tổng quan, tòa nhà, phòng, năng lượng, cảnh báo, AI, báo cáo, ROI | Chờ chạy trình duyệt |
| UX-02 | Metadata tòa/phòng đọc từ CSV, không nhầm sức chứa với hiện diện | Đã thiết kế; cần kiểm tra trình duyệt |
| UX-03 | Loading, lỗi tải CSV/API và dữ liệu trống có thông báo | Có trạng thái UI; chưa kiểm thử |
| UX-04 | Biểu đồ không tự dựng điểm dữ liệu khi thiếu telemetry | Đã thiết kế; cần kiểm tra trình duyệt |
| UX-05 | Cảnh báo không lấy nhãn mô phỏng làm detection đã chạy | Đã thiết kế; cần kiểm tra trình duyệt |
| UX-06 | AI/RAG unavailable không nhận câu hỏi hoặc bịa trả lời | Đã thiết kế; cần kiểm tra trình duyệt |
| UX-07 | ROI không trình bày tiết kiệm mô phỏng như kết quả thực | Đã thiết kế; cần kiểm tra trình duyệt |
| UX-08 | Layout dùng được trên viewport hẹp | Có responsive CSS; chưa kiểm tra trực quan |
| UX-09 | Có thể dùng điều hướng bằng bàn phím và nhãn cho một số điều khiển | Đã thêm nhãn/keyboard cơ bản; cần accessibility review |
| UX-10 | Không có thao tác điều khiển thiết bị thật | Đạt theo phạm vi code prototype hiện tại; chưa có kiểm thử độc lập |

## Kiểm tra cần thực hiện khi môi trường sẵn sàng

1. Chạy static server từ thư mục gốc repository và mở `frontend/index.html`.
2. Xác nhận tải CSV thành công; thử mô phỏng lỗi/thiếu file và xác nhận empty/error states.
3. Thử điều hướng, lọc tòa, tìm phòng, mở chi tiết và bàn phím ở desktop/mobile.
4. Khi TV2/TV3 cung cấp môi trường tích hợp, kiểm tra loading, lỗi HTTP, payload rỗng, timeout và RAG không khả dụng.
5. Ghi thiết bị/browser, người review, kết quả, ảnh chụp và issue cần sửa; yêu cầu TV1/đồng đội review độc lập.

## Giới hạn

- Không có bộ dữ liệu sensor đầy đủ trong checkout, không có API backend, detection service hoặc RAG.
- Chưa có tiêu chí UX chính thức, browser/device matrix hoặc người dùng thử.
- Chưa xác nhận bằng kiểm thử rằng các tệp JavaScript/CSS chạy thành công; không dùng báo cáo này như bằng chứng test đã pass.
