# Data Dictionary V1.0

## Bảng và khóa
| File | Khóa / ý nghĩa |
|---|---|
| raw/toa_nha.csv | building_id, building_name |
| raw/phong_hoc.csv | room_id PK, building_id FK, capacity (người), area_m2 (m²), ac_kw/light_kw/other_kw/base_kw (công suất kW) |
| raw/thoi_khoa_bieu.csv | room_id, start_time, end_time, expected_students; lịch dự kiến, có thể hủy thực tế |
| raw/cam_bien_raw.csv | Có lỗi cố ý, không bảo đảm khóa duy nhất |
| processed/cam_bien_clean.csv | PK ghép room_id, timestamp |
| processed/train.csv, validation.csv, test.csv | Cùng schema clean, không giao nhau theo thời gian |
| labels/events.csv | event_id PK, room_id, event_type, start_time, end_time, week, split, duration_minutes, is_waste, is_power_anomaly, excess_energy_kwh |
| labels/ground_truth.csv | room_id + timestamp; true_occupancy, true_temperature_c, normal_power_kw; chỉ đánh giá |
| stress_test/malformed_samples.csv | Trích các bản ghi trùng và sai công suất từ raw |
| raw/gia_dien.csv | tariff_id, nhóm khách hàng, cấp áp, giới hạn bậc, đơn giá, hiệu lực, VAT, mục đích |
| tap_nho.csv | 6 dòng độc lập để kiểm phép tính: tổng 1.26 kWh |

## Sensor schema (raw/clean/splits)
| Field | Type | Unit / semantics |
|---|---|---|
| timestamp | ISO 8601 string | +07:00, đầu khoảng đo 5 phút |
| room_id | string | A101…C110 |
| building_id | string | B001…B003 |
| power_kw | float | kW, công suất trung bình, >=0 ở clean |
| energy_kwh | float | kWh, power_kw/12 làm tròn 6 chữ số |
| temperature_c | float | °C, giá trị cảm biến, có thể drift |
| outdoor_temp_c | float | °C, nhiệt độ ngoài trời giả lập |
| humidity_pct | float | %, [0,100] |
| occupancy_count | int | số người ghi nhận, không vượt capacity, có thể sai |
| scheduled | int | 0 hoặc 1, có lịch tại thời điểm đo |
| ac_on | int | 0 hoặc 1, trạng thái điều hòa |
| light_on | int | 0 hoặc 1, trạng thái đèn |
| sensor_status | string | OK nghĩa là không có cờ lỗi báo từ thiết bị; không bảo đảm đo đúng |

## Quy ước sự kiện
AC_WASTE: điều hòa bật trong phòng trống; LIGHT_WASTE: đèn bật trong phòng trống; AFTER_HOURS: cả hai bật ngoài giờ; POWER_SPIKE: tải tăng bất thường; SENSOR_DRIFT: nhiệt độ lệch dần; OCCUPANCY_FAULT: cảm biến báo 0 khi có người; MISSING_DATA: mất mẫu; DUPLICATE: mẫu trùng; INVALID_DATA: công suất/điện năng âm; EXTRA_CLASS: hoạt động ngoài lịch hợp lệ.
