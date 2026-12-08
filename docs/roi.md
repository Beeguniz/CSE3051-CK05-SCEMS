# Phân tích ROI SCEMS

**Phiên bản:** 1.0-draft  
**Trạng thái:** Kịch bản mô phỏng, chưa phải cam kết tài chính

## 1. Mục tiêu

Đánh giá liệu việc triển khai SCEMS có đáng thực hiện sau khi tính cả lợi ích
tiềm năng, chi phí vận hành và chi phí do cảnh báo sai/bỏ sót hay không.

## 2. Công thức

```text
Lợi ích ròng = Giá trị điện tiết kiệm
             - Chi phí false positive
             - Chi phí false negative
             - Chi phí vận hành

ROI (%) = (Lợi ích ròng - Chi phí đầu tư) / Chi phí đầu tư * 100

Payback (tháng) = Chi phí đầu tư / Lợi ích ròng hàng tháng
```

Không được dùng `ground_truth` hoặc `simulated_waste_kwh` để gọi là tiền đã
tiết kiệm. Đây chỉ là đầu vào đánh giá/kịch bản.

## 3. Biến đầu vào

| Biến | Ý nghĩa | Nguồn/trạng thái |
|---|---|---|
| `baseline_kwh` | Điện năng nếu không có can thiệp | Metric contract; cần baseline đã duyệt |
| `avoidable_kwh` | Phần điện có thể tránh sau xác nhận | Detector + human confirmation |
| `price_vnd_kwh` | Giá điện áp dụng | Bảng tariff; hiện là giả định mô phỏng |
| `implementation_cost` | Phần cứng, tích hợp, triển khai | Chưa có báo giá |
| `maintenance_cost` | Vận hành, lưu trữ, hiệu chỉnh | Cần ước tính theo năm |
| `C_FP` | Chi phí xử lý một báo nhầm | Cần phỏng vấn operator |
| `C_FN` | Chi phí bỏ sót một sự kiện | Cần đánh giá nghiệp vụ |
| `confirmation_rate` | Tỷ lệ cảnh báo được xác nhận đúng | Cần pilot/human review |

Giá 2.030 VND/kWh trong Dataset V1.0 chỉ là kịch bản nếu chưa xác minh cấp
điện áp và hợp đồng thực tế của trường.

## 4. Tính chi phí sai

```text
Chi phí sai = N_FP * C_FP + N_FN * C_FN
```

`N_FP` và `N_FN` phải lấy từ evaluator trên tập validation/test được ghi rõ;
không đếm tổng số rule hit thay cho false positive. Nếu chi phí `C_FN` cao,
ngưỡng detection có thể ưu tiên recall nhưng phải công khai số false alarm.

## 5. Ví dụ minh họa có nhãn mô phỏng

Giả sử một kịch bản có:

- `avoidable_kwh = 100 kWh/tháng`;
- `price_vnd_kwh = 2.030 VND/kWh`;
- `C_FP = 20.000 VND`, `C_FN = 50.000 VND`;
- `N_FP = 10`, `N_FN = 2`;
- chi phí vận hành tháng là `300.000 VND`.

```text
Giá trị điện tránh được = 100 * 2.030 = 203.000 VND
Chi phí sai = 10 * 20.000 + 2 * 50.000 = 300.000 VND
Lợi ích ròng = 203.000 - 300.000 - 300.000 = -397.000 VND/tháng
```

Kịch bản này không có lợi ích ròng dương. Đây là ví dụ phương pháp tính, không
phải kết quả của campus.

## 6. Khoảng tin cậy và độ nhạy

Khi có dữ liệu pilot, báo cáo ít nhất ba kịch bản:

| Kịch bản | Tỷ lệ tiết kiệm | Giá điện | False alarm | Mục đích |
|---|---:|---:|---:|---|
| Thận trọng | thấp | thấp | cao | Kiểm tra rủi ro |
| Cơ sở | trung bình | giá đã xác minh | quan sát được | Quyết định chính |
| Tốt | cao | cao | thấp | Phân tích upside |

Khoảng tin cậy phải tính từ các tuần/nhóm phòng độc lập; không dùng một con số
điểm để che giấu độ bất định của dữ liệu mô phỏng.

## 7. Tiêu chí khuyến nghị triển khai

Chỉ khuyến nghị pilot human-in-the-loop khi đồng thời thỏa:

- recall detection đạt ngưỡng nhóm đã thống nhất;
- false alarms/phòng/tuần không vượt ngân sách vận hành;
- người vận hành xác nhận được nguồn và nguyên nhân cảnh báo;
- lợi ích ròng dương trong kịch bản cơ sở và không âm trong kịch bản thận trọng;
- có kế hoạch retention, quyền truy cập, rollback và người chịu trách nhiệm.

Nếu chưa đạt, chỉ chạy shadow mode để thu thập bằng chứng; không tự động hóa
thao tác thiết bị.

## 8. Dữ liệu còn cần bổ sung

- Hóa đơn hoặc biểu giá đã được trường xác nhận.
- Công suất và lịch vận hành thực tế của thiết bị.
- Thời gian operator xử lý một cảnh báo.
- Chi phí lắp đặt, lưu trữ, bảo trì và hiệu chỉnh sensor.
- Đánh giá độc lập trên dữ liệu pilot ngoài Dataset V1.0.
