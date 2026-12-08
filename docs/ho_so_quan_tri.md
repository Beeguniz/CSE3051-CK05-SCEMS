# Hồ sơ quản trị SCEMS

**Phiên bản:** 1.0-draft  
**Phạm vi:** Dataset V1.0 và bản demo cuối kỳ  
**Chủ sở hữu nghiệp vụ đề xuất:** Nhóm SCEMS - CK05  
**Người phê duyệt triển khai thật:** Đơn vị quản lý cơ sở vật chất của trường

## 1. Mục đích và giới hạn

SCEMS hỗ trợ theo dõi năng lượng, hiện diện theo phòng và phát hiện dấu hiệu
lãng phí/bất thường. Kết quả là thông tin hỗ trợ quyết định, không phải lệnh
điều khiển thiết bị và không phải kết luận về cá nhân.

Dataset V1.0 là dữ liệu mô phỏng. Mọi KPI, số kWh tiết kiệm, chi phí và ROI
trong demo phải ghi `[MÔ PHỎNG]`; không dùng để cam kết mức tiết kiệm thực tế.

## 2. Phân loại dữ liệu

| Nhóm | Ví dụ | Mức nhạy cảm | Quy tắc |
|---|---|---:|---|
| Metadata cơ sở | building, room, capacity | Thấp | Được dùng cho dashboard và tài liệu |
| Telemetry | power, energy, temperature, occupancy_count | Trung bình | Chỉ dùng theo phòng; không suy ra danh tính |
| Lịch học | start/end, expected_students | Trung bình | Chỉ dùng cho tính toán theo lịch |
| Cảnh báo | event type, severity, status, description | Trung bình | Giới hạn người vận hành, lưu vết thay đổi |
| Ground truth | nhãn đánh giá event | Nội bộ đánh giá | Không dùng tạo KPI vận hành |
| Giá điện | tariff, price_vnd_kwh | Kịch bản | Phải ghi rõ giả định/chưa xác minh |

## 3. Riêng tư và công bằng

- Không lưu họ tên, MSSV, khuôn mặt, thiết bị cá nhân hoặc định danh người học.
- `occupancy_count` chỉ là tổng số theo phòng; không dùng để chấm điểm cá nhân,
  điểm danh hoặc suy luận hành vi của một người.
- Không dùng cảnh báo để xử phạt người học/giảng viên nếu chưa có xác nhận của
  người có thẩm quyền và quy trình nghiệp vụ riêng.
- Khi chuyển sang dữ liệu thật, phải thực hiện đánh giá tác động riêng tư,
  xác định căn cứ thu thập, thông báo mục đích và kiểm tra sai lệch giữa các
  loại phòng/tòa nhà.

## 4. Lưu trữ và xóa dữ liệu

| Dữ liệu | Bản demo | Đề xuất khi triển khai thật |
|---|---|---|
| Dataset mô phỏng | Lưu cùng release để tái lập | Giữ theo phiên bản dataset |
| Telemetry theo phòng | SQLite cục bộ | Xóa hoặc tổng hợp sau 90 ngày, chờ phê duyệt |
| Cảnh báo | Giữ trong database demo | Giữ theo quy trình vận hành và audit |
| Log AI/API | Không chứa prompt có dữ liệu cá nhân | Giới hạn thời hạn, loại bỏ secret và dữ liệu nhạy cảm |

Thời hạn 90 ngày là giả định thiết kế, chưa phải chính sách chính thức. Chủ sở
hữu dữ liệu phải phê duyệt trước khi áp dụng.

## 5. Quyền truy cập và trách nhiệm

| Vai trò | Quyền tối thiểu |
|---|---|
| Viewer | Đọc KPI, biểu đồ và báo cáo |
| Operator | Đọc dữ liệu, xác nhận và giải quyết cảnh báo |
| Evaluator | Đọc dataset/evaluation, không sửa dữ liệu vận hành |
| Maintainer | Triển khai source, migration và cấu hình; không tự phê duyệt thay đổi của mình |

Repository phải dùng Pull Request, CI xanh và ít nhất một reviewer cho thay đổi
vào `main`. Không commit `.env`, secret, database production hoặc dữ liệu thật.

## 6. An toàn AI và human-in-the-loop

- Hard constraints của schema và application code chạy trước mọi kết quả AI.
- Detector/LLM chỉ tạo chỉ báo hoặc đề xuất; người vận hành quyết định xử lý.
- LLM không được tự gọi hành động bật/tắt AC, đèn hoặc thiết bị.
- Nếu LLM lỗi, timeout hoặc không có model, hệ thống dùng fallback xác định và
  vẫn phục vụ API/dashboard cốt lõi.
- Cảnh báo trùng phải được khử trước khi hiển thị; thay đổi trạng thái phải
  theo `OPEN -> ACKNOWLEDGED -> RESOLVED`.

## 7. Xử lý sự cố

1. Tạm dừng hành động tự động hoặc chuyển hệ thống về read-only.
2. Ghi nhận thời điểm, endpoint/module, dữ liệu ảnh hưởng và người phát hiện.
3. Kiểm tra dữ liệu sai, cảnh báo trùng, truy cập trái phép hoặc lỗi model.
4. Thông báo chủ sở hữu hệ thống và người phụ trách dữ liệu.
5. Khôi phục từ bản dữ liệu/source đã kiểm soát; không sửa lịch sử audit.
6. Viết postmortem: nguyên nhân, phạm vi, biện pháp khắc phục và test hồi quy.

Các tình huống phải chuyển sang human review: sai lệch nghiêm trọng giữa sensor
và vận hành thực tế, false alarm lặp lại, dữ liệu thiếu kéo dài, model không
có baseline, hoặc đề xuất ảnh hưởng đến hoạt động lớp học.

## 8. Tiêu chí giám sát

- API health và tỷ lệ lỗi HTTP.
- Tỷ lệ bản ghi thiếu/sai/trùng.
- Số cảnh báo theo loại, false alarms/phòng/tuần và độ trễ xử lý.
- Precision/recall/F1 trên tập đánh giá được khóa; không tinh chỉnh trên test.
- Chênh lệch metric giữa tòa nhà/phòng nếu có dữ liệu thật.
- Tỷ lệ fallback của LLM và số đề xuất bị người vận hành từ chối.

## 9. Tiêu chí dừng hoặc rollback

Chuyển về read-only và rollback detector/LLM khi có một trong các điều kiện:

- Hệ thống tạo thao tác thiết bị không qua xác nhận.
- Dữ liệu cá nhân xuất hiện ngoài phạm vi đã phê duyệt.
- False alarm vượt ngưỡng đã thống nhất trong hai kỳ liên tiếp.
- Recall giảm dưới ngưỡng nghiệm thu hoặc dữ liệu drift chưa được đánh giá.
- API trả dữ liệu không nhất quán với metric contract.
- Không xác định được nguồn hoặc phiên bản của một kết quả quan trọng.

Việc bật lại phải có bản sửa, test hồi quy, review và ghi nhận quyết định.

## 10. Quyết định triển khai hiện tại

Với Dataset V1.0, SCEMS chỉ nên chạy ở chế độ demo/read-only hoặc
human-in-the-loop. Không đủ bằng chứng để tuyên bố tiết kiệm điện thực tế hoặc
tự động điều khiển thiết bị trong campus.
