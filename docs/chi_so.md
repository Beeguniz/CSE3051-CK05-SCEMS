# SCEMS - Metric Contract V1.0

Tài liệu này là hợp đồng chỉ số dùng chung cho API, dashboard, báo cáo tuần và đánh giá detection. Dataset hiện tại là dữ liệu mô phỏng; các kết quả phải được gắn nhãn `[MÔ PHỎNG]` khi trình bày bên ngoài phạm vi kiểm thử.

## Quy ước chung

- `start_time` là cận dưới, bao gồm.
- `end_time` là cận trên, không bao gồm.
- Timestamp dùng chuỗi ISO 8601 và phải thống nhất timezone.
- Nguồn vận hành là `sensor_readings`; không dùng `ground_truth` để tạo KPI vận hành.
- Bản ghi sensor hợp lệ phải có `sensor_status = 'OK'` và thỏa các CHECK constraint của schema.
- Khi không có bản ghi, tổng và số lượng trả về `0`; trung bình/tỷ lệ không xác định trả về `NULL` nếu query không thể tính có ý nghĩa.

## Chỉ số năng lượng

| Tên API | Ý nghĩa | Công thức | Đơn vị | Nguồn |
|---|---|---|---|---|
| `total_energy_kwh` | Tổng điện năng trong khoảng lọc | `SUM(energy_kwh)` | kWh | `get_energy_summary`, `get_total_energy` |
| `average_power_kw` | Công suất trung bình theo mẫu | `AVG(power_kw)` | kW | `get_energy_summary` |
| `peak_power_kw` | Công suất lớn nhất theo mẫu | `MAX(power_kw)` | kW | `get_energy_summary` |
| `total_readings` | Số mẫu sensor được tính | `COUNT(*)` | mẫu | `get_energy_summary` |
| `monitored_rooms` | Số phòng có mẫu sensor | `COUNT(DISTINCT room_id)` | phòng | `get_energy_summary` |
| `daily.total_energy_kwh` | Điện năng theo ngày lịch | `SUM(energy_kwh)` nhóm theo `YYYY-MM-DD` | kWh | `get_daily_energy` |

`energy_kwh` được sinh từ công suất trung bình của chu kỳ 5 phút:

```text
energy_kwh = power_kw × 5 / 60
```

Không cộng `power_kw` để thay thế cho điện năng.

## Chỉ số hiện diện

| Tên API | Ý nghĩa | Công thức/điều kiện | Đơn vị |
|---|---|---|---|
| `scheduled_readings` | Mẫu nằm trong ít nhất một lịch | Có schedule tại timestamp | mẫu |
| `valid_occupancy_readings` | Mẫu dùng được để tính utilization | Có schedule và `expected_students > 0` | mẫu |
| `average_actual_occupancy` | Số người trung bình quan sát được | `AVG(occupancy_count)` trên mẫu hợp lệ | người |
| `average_expected_occupancy` | Số người dự kiến trung bình | `AVG(expected_students)` trên mẫu hợp lệ | người |
| `occupancy_utilization_pct` | Mức sử dụng so với lịch dự kiến | `100 × SUM(actual) / SUM(expected)` trên mẫu hợp lệ | % |
| `energy_during_scheduled_kwh` | Điện năng trong thời gian có lịch | `SUM(energy_kwh)` khi có schedule | kWh |
| `energy_during_valid_occupancy_kwh` | Điện năng trong mẫu đủ điều kiện occupancy | `SUM(energy_kwh)` trên mẫu hợp lệ | kWh |

Underutilization chỉ là chỉ báo sàng lọc, không tự động kết luận phòng lãng phí. Sensor occupancy có thể sai và không đại diện cho danh tính cá nhân.

## Chỉ số phát hiện lãng phí

| Tên | Ý nghĩa | Quy tắc hiện tại |
|---|---|---|
| `AC_WASTE` | Điều hòa bật khi không ghi nhận người | `ac_on = 1 AND occupancy_count = 0` |
| `LIGHT_WASTE` | Đèn bật khi không ghi nhận người | `light_on = 1 AND occupancy_count = 0` |
| `AFTER_HOURS` | Thiết bị bật ngoài lịch khi không ghi nhận người | `scheduled = 0 AND occupancy_count = 0 AND (ac_on = 1 OR light_on = 1)` |
| `POWER_SPIKE` | Công suất vượt baseline train theo phòng/AC/đèn | `power_kw > median + 6 × max(1.4826 × MAD, 0.05)` |

- Event lãng phí cần tối thiểu 10 phút; POWER_SPIKE cần 5 phút. Nhóm theo `room_id + event_type`.
- Hai mẫu liên tiếp được xem là liên tục khi cách nhau đúng 5 phút.
- `excess_energy_kwh` chỉ được cộng cho `AC_WASTE` và `LIGHT_WASTE` để tránh đếm trùng.
- `AFTER_HOURS` và `POWER_SPIKE` hiện là chỉ báo chẩn đoán, chưa phải xác nhận tiết kiệm.
- Rule hit chưa phải precision/recall của AI; các metric đánh giá phải được tính riêng trên ground truth và tập test khóa.

## Chỉ số cảnh báo

| Tên | Ý nghĩa |
|---|---|
| `total_alerts` | Tổng số cảnh báo vận hành |
| `open_alerts` | Cảnh báo đang mở |
| `acknowledged_alerts` | Cảnh báo đã được xác nhận |
| `resolved_alerts` | Cảnh báo đã xử lý |
| `low/medium/high/critical_alerts` | Phân bổ theo mức độ |

Vòng đời hiện tại:

```text
OPEN -> ACKNOWLEDGED -> RESOLVED
```

Không cho phép quay lui trạng thái hoặc bỏ qua bước xác nhận.

## Chỉ số đánh giá detector

Khi triển khai evaluator, dùng ghép sự kiện theo phòng, loại event và độ chồng lấn thời gian:

```text
precision = TP / (TP + FP)
recall    = TP / (TP + FN)
F1        = 2 × precision × recall / (precision + recall)
false_alarms_per_room_week = FP / số phòng / số tuần
```

Threshold phải được chọn trên validation. Test chỉ được dùng một lần để báo cáo kết quả cuối; không tinh chỉnh threshold sau khi xem test.

## Kiểm chứng tối thiểu

Mỗi thay đổi KPI phải kiểm tra:

1. Bộ dữ liệu rỗng trả về giá trị an toàn.
2. Lọc `start_time`/`end_time` dùng cận `[start, end)`.
3. Tính trên bộ mẫu nhỏ có đáp án tính tay.
4. Không sử dụng bảng ground truth trong các query vận hành.
5. Kết quả API và query module có cùng định nghĩa.
