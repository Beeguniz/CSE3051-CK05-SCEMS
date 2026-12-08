# SCEMS - Đánh giá detector V1.0

## Cấu hình hiện tại: POWER_SPIKE hệ số 6, thời lượng 5 phút

Cập nhật này thay thế cấu hình hệ số 8/10 phút bên dưới. Baseline vẫn học
median/MAD theo phòng và trạng thái thiết bị từ train, sàn scale 0,05 kW.
Validation chọn trong hệ số 3/4/6/8/10 và thời lượng 5/10/15/20 phút,
chi phí giả định FP=FN=1. Spike ngắn một mẫu trước đây bị loại bởi ngưỡng 10 phút.
Các sự kiện lãng phí vẫn yêu cầu 10 phút. Tham số `power_spike_factor` trong
Python hiện là hệ số MAD, không còn là tỷ lệ công suất lắp đặt.

Kết quả validation qua detector production:

| Nhóm | TP | FP | FN | Precision | Recall | FP/phòng/tuần |
|---|---:|---:|---:|---:|---:|---:|
| POWER_SPIKE | 9 | 1 | 0 | 90% | 100% | 0,016667 |
| Lãng phí | 40 | 56 | 0 | 41,67% | 100% | 0,933333 |
| Tổng | 49 | 57 | 0 | 46,23% | 100% | 0,95 |

Chưa chạy lại test cho cấu hình này. Validation đã được dùng nhiều lần để
phát triển nên không phải bằng chứng tổng quát hóa độc lập. Precision lãng phí
vẫn thấp. Không kết luận toàn hệ thống đạt nghiệm thu từ kết quả này.
Tái lập: `python scripts/evaluate_power_baseline.py` và
`python scripts/evaluate_detection.py --split validation`.

## Lịch sử baseline POWER_SPIKE (đã thay thế)

Các số liệu V1 bên dưới là lịch sử, không mô tả detector hiện tại.
Baseline mới học median và MAD từ train, theo phòng và trạng thái AC/đèn.
Validation chọn hệ số 8, tối thiểu 10 phút, chi phí giả định FP=FN=1.
Validation: TP=5, FP=0, FN=4; recall 55,56%.
Test đánh giá lại: TP=4, FP=0, FN=3; recall 57,14%, precision 100%.
Test này đã được xem trước đó, không phải bằng chứng holdout độc lập mới.
Detector production dùng baseline này; cần file train.csv và khởi động lại sau khi thay train.
Không có baseline cho phòng/trạng thái mới thì chưa phát hiện spike cho nhóm đó.
Recall bất thường vẫn chưa đạt; cần dữ liệu đánh giá mới trước nghiệm thu.
Tái lập: `python scripts/evaluate_power_baseline.py --test`.

## Phạm vi

- Tập đánh giá: `test` độc lập, khoảng thời gian 23/11/2026 đến 29/11/2026.
- Ground truth: `data/labels/events.csv`.
- Detector: rule-based trong `app/queries/waste_queries.py`.
- Ngưỡng ghép event: cùng `room_id`, cùng `event_type`, chồng lấn thời gian tối thiểu 50%.
- Lệnh tái lập:

```powershell
python scripts/evaluate_detection.py --split test
```

## Kết quả

| Event type | Ground truth | Detected | TP | FP | FN |
|---|---:|---:|---:|---:|---:|
| AC_WASTE | 18 | 27 | 18 | 9 | 0 |
| AFTER_HOURS | 5 | 37 | 5 | 32 | 0 |
| LIGHT_WASTE | 10 | 19 | 10 | 9 | 0 |
| POWER_SPIKE | 7 | 1 | 1 | 0 | 6 |
| **Tổng** | **40** | **84** | **34** | **50** | **6** |

| Metric | Kết quả |
|---|---:|
| Precision | 40,4762% |
| Recall | 85,0000% |
| F1 | 54,8387% |
| False alarms/phòng/tuần | 1,666667 |

## Đối chiếu KPI CK05

| KPI | Mục tiêu | Kết quả | Trạng thái |
|---|---:|---:|---|
| Recall phát hiện event | >= 85% | 85,00% | Đạt sát ngưỡng |
| False alarms/phòng/tuần | <= 1 | 1,666667 | Không đạt |

## Nhận xét và giới hạn

- Kết quả này là đánh giá rule-based, chưa phải hiệu năng mô hình AI.
- Recall tổng đạt đúng ngưỡng nhưng precision thấp do nhiều false positive ở `AFTER_HOURS`.
- `POWER_SPIKE` bỏ sót 6/7 event; ngưỡng `1.20 × installed_total_kw` cần được chọn lại trên validation.
- Chưa tinh chỉnh trên test. Mọi thay đổi threshold phải được chọn trên validation rồi chạy lại test một lần.
- Dataset là mô phỏng; kết quả không chứng minh mức tiết kiệm trong campus thực tế.

## Quyết định triển khai

Chưa nên tự động hóa thao tác vật lý. Có thể dùng detector ở chế độ shadow/human-in-the-loop, ưu tiên cải thiện `AFTER_HOURS` và `POWER_SPIKE`, sau đó đánh giá lại trên validation và test khóa.
