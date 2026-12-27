# 3. Dataset và chất lượng dữ liệu

> Cập nhật bàn giao: chỉ bản ghi `sensor_status = OK` được dùng cho KPI; `MISSING`, `INVALID`, `STALE` và `OCCUPANCY_FAULT` được phân loại `SENSOR_FAULT`.

**Phiên bản:** 1.2
**Ngày cập nhật:** 15/12/2026
**Trạng thái:** Bản hiện hành dùng cho nghiệm thu

## 3.1 Phạm vi Dataset V1.0

- 3 tòa nhà, 30 phòng học.
- Mẫu sensor được ghi theo chu kỳ 5 phút.
- Khoảng thời gian: 05/10/2026 đến 29/11/2026.
- Dữ liệu mô phỏng gồm lịch học, occupancy, trạng thái điều hòa, trạng thái đèn,
  công suất, điện năng và một số lỗi sensor có kiểm soát.
- Dữ liệu đánh giá được tách theo thời gian, không random leak giữa train,
  validation và test.

## 3.2 Kết quả audit

| Chỉ tiêu | Giá trị |
|---|---:|
| Mẫu kỳ vọng | 483.840 |
| Mẫu raw | 483.750 |
| Mẫu clean | 483.693 |
| Missing | 120 |
| Duplicate | 30 |
| Invalid | 27 |
| Số checks đạt | 25/25 |

Audit không phát hiện lỗi về khóa duy nhất, phòng/tòa nhà, biến nhị phân,
occupancy, chuyển đổi năng lượng, timestamp trên lưới 5 phút, tách dữ liệu theo
thời gian hoặc việc đưa nhãn ground truth vào feature runtime.

## 3.3 Từ điển trường dữ liệu chính

| Nhóm | Trường | Ý nghĩa |
|---|---|---|
| Định danh | `building_id`, `room_id`, `timestamp` | Xác định phạm vi và thời điểm đo |
| Năng lượng | `power_kw`, `energy_kwh` | Công suất tức thời và điện năng theo mẫu |
| Thiết bị | `ac_on`, `light_on` | Trạng thái điều hòa và đèn |
| Hiện diện | `occupancy_count`, `expected_students`, `scheduled` | Số người, số kỳ vọng và lịch |
| Chất lượng | `sensor_status`, missing/duplicate/invalid | Khả năng sử dụng bản ghi |
| Nhãn offline | `event_type`, event interval, estimated waste | Chỉ dùng cho đánh giá detector |

Với chu kỳ 5 phút:

```text
energy_kwh = power_kw * 5 / 60
```

Bản ghi missing hoặc invalid bị loại khỏi KPI; hệ thống không tự động thay bằng
0 vì việc này có thể làm sai tổng điện năng và tỷ lệ hiện diện.

## 3.4 Quy trình kiểm soát chất lượng

1. Kiểm tra schema, khóa và quan hệ phòng - tòa nhà.
2. Kiểm tra timestamp có nằm trên lưới 5 phút và không trùng khóa ghép.
3. Kiểm tra miền giá trị của công suất, điện năng, occupancy và biến nhị phân.
4. Kiểm tra tính nhất quán giữa `power_kw`, `energy_kwh` và thời lượng mẫu.
5. Kiểm tra tách thời gian và bảo đảm nhãn offline không đi vào feature runtime.
6. Ghi lại kết quả audit để có thể lặp lại từ repository sạch.

Lệnh kiểm tra:

```powershell
.\.venv\Scripts\python.exe scripts/kiem_tra_du_lieu.py
```

## 3.5 Giới hạn và cách diễn giải

Dataset là dữ liệu mô phỏng, không đại diện hoàn toàn cho campus thực tế.
Occupancy được tổng hợp theo phòng, không chứa danh tính cá nhân. Giá điện và
chi phí ROI là giả định cần được xác minh trước khi áp dụng vận hành. Kết quả
detector phải được đọc cùng phạm vi thời gian, tòa nhà và tiêu chí đánh giá;
không dùng ground truth để tạo cảnh báo runtime.

## 3.6 Nguồn gốc và tài liệu tham khảo dataset

Dataset V1.0 là **dữ liệu IoT mô phỏng do nhóm tự sinh**, không sao chép trực tiếp
từ một bộ dữ liệu công khai cụ thể. Hai bộ dữ liệu UCI dưới đây chỉ được tham
khảo để định hướng các trường năng lượng và hiện diện; không có bản ghi UCI nào
được nhập trực tiếp hoặc dùng để hiệu chỉnh Dataset V1.0:

- UCI Appliances Energy Prediction:
  https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction
- UCI Occupancy Detection:
  https://archive.ics.uci.edu/dataset/357/occupancy-detection

Nguồn tạo và kiểm tra dataset nội bộ được truy vết như sau:

| Nguồn | Vai trò |
|---|---|
| `scripts/sinh_du_lieu.py` | Sinh chuỗi sensor, lịch học và sự kiện có kiểm soát |
| `config/simulation.json` | Seed, khoảng thời gian, chu kỳ 5 phút và cấu hình sự kiện |
| `scripts/kiem_tra_du_lieu.py` | Thực hiện 25 kiểm tra chất lượng và xuất audit |
| `scripts/nap_du_lieu.py` | Kiểm tra CSV và nạp dữ liệu vào SQLite |
| `app/database/schema.sql` | Định nghĩa schema, ràng buộc và khóa dữ liệu |
| `README_DATASET.md` | Hướng dẫn tái sinh, kiểm tra và giới hạn phát hành |

Nguồn tham khảo giá điện là Quyết định 2892/QĐ-BCT ngày 31/10/2026 và bài công
bố của Cổng Thông tin điện tử Chính phủ:
https://baochinhphu.vn/chi-tiet-bieu-gia-ban-le-dien-moi-ap-dung-tu-ngay-1-11-2026-102261104104434646.htm
Giá điện trong SCEMS chỉ là kịch bản giả định để minh họa ROI, không phải hóa đơn
lịch sử của trường và cần xác minh theo hợp đồng thực tế.

Các tài liệu phương pháp của dự án gồm đề bài CK05, sổ tay triển khai nhóm và
tài liệu thực hành CSE3051. Các tài liệu này định hướng yêu cầu, quy trình kiểm
thử và cách ghi nhận bằng chứng; không phải là nguồn bản ghi sensor.

Khi phát hành lại dataset, cần ghi rõ phiên bản generator, seed, cấu hình và
thời điểm audit. Không đưa dữ liệu cá nhân, secret, `.env`, `.venv` hoặc database
production vào repository.
