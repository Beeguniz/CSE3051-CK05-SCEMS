# 4. Kiểm thử và đánh giá

> Cập nhật bàn giao: ma trận test bao phủ Auth/RBAC, energy/occupancy, waste/alerts, Assistant/RAG, sensor fault, MFA và agent confirmation.

**Phiên bản:** 1.2
**Ngày cập nhật:** 15/12/2026
**Trạng thái:** Bản hiện hành dùng cho nghiệm thu

## 4.1 Chiến lược kiểm thử

Kiểm thử gồm unit test cho truy vấn và detector, API test cho response contract
và phân quyền, regression test cho chatbot/automation và đánh giá offline trên
split dữ liệu đã khóa. Test dùng database tạm, không ghi vào `data/scems.db`.

## 4.2 Kết quả regression

Kết quả hiện tại: `114 passed, 1 warning`; `git diff --check: passed`.
Warning là deprecation warning từ Starlette/AnyIO, không phải test failure. CI
chạy lại cùng bộ pytest trên Pull Request.

## 4.3 Detector runtime

| Rule | Điều kiện | Persistence |
|---|---|---:|
| `AC_WASTE` | AC bật và occupancy bằng 0 | 10 phút |
| `LIGHT_WASTE` | Đèn bật và occupancy bằng 0 | 10 phút |
| `AFTER_HOURS` | Ngoài lịch, phòng trống, 18:00-06:00 | 40 phút |
| `POWER_SPIKE` | Power > median + `6 * max(1.4826*MAD, 0.05)` | 5 phút |

Các mẫu liên tiếp được nhóm theo phòng và loại sự kiện. Các rule AC/LIGHT/
AFTER_HOURS chồng lấn trong cùng khoảng được gộp thành một operational incident.

## 4.4 KPI bàn giao duy nhất

SCEMS chỉ dùng **operational incident** làm KPI cảnh báo chính. Type-level counts
chỉ dùng để debug và truy vết, không phải KPI nghiệm thu thứ hai.

| Metric | Kết quả locked test |
|---|---:|
| Precision | 81,63% |
| Recall | 100% |
| F1 | 89,89% |
| False alarms/room/week | 0,30 |

KPI được tính sau khi khóa logic và ngưỡng trên split test. Ground truth chỉ dùng
cho đánh giá offline, không được dùng để tạo cảnh báo runtime.

## 4.5 Alert và automation

- Alert lifecycle: `OPEN -> ACKNOWLEDGED -> RESOLVED`.
- Sự kiện chồng lấn được coalesce trước khi insert alert.
- Đồng bộ detector idempotent, tránh tạo cảnh báo trùng.
- Weekly report cùng week/building scope không tạo bản ghi trùng.
- Ollama fallback không làm mất backend facts và phải trả rõ `limitations`.
- AI không trực tiếp điều khiển thiết bị điện.

## 4.6 Đánh giá AI và RAG

Chatbot được kiểm tra với energy, waste, occupancy, alerts, weekly report, câu
hỏi nhiều ý và câu hỏi ngoài phạm vi. Kết quả phải giữ đúng building/room scope,
lấy số liệu từ backend, không bịa số và công khai `status`, `source` cùng
`limitations`. Khi Ollama không sẵn sàng, deterministic fallback phải trả lời
được từ context backend.

### 4.6.1 Bộ câu hỏi tối thiểu

| Nhóm | Ví dụ | Điều phải kiểm tra |
|---|---|---|
| Energy | `Tòa B tiêu thụ bao nhiêu điện?` | Đúng building scope và backend facts |
| So sánh | `Tòa A hay Tòa B dùng nhiều điện hơn?` | Đủ hai phạm vi và kết luận đúng |
| Waste | `Phòng nào lãng phí nhiều nhất?` | Xếp hạng theo `estimated_waste_kwh` |
| Occupancy | `Tỷ lệ hiện diện theo lịch là bao nhiêu?` | Đúng KPI occupancy |
| Alerts | `Hiện có bao nhiêu cảnh báo mở?` | Đúng trạng thái và số lượng |
| Weekly | `Tóm tắt tuần của Tòa B` | Đúng tuần, tòa nhà và giới hạn |
| Multi-intent | `Tòa B dùng điện bao nhiêu và có waste không?` | Không trộn scope energy/waste |
| Ngoài phạm vi | `Hãy kể một câu chuyện` | Từ chối an toàn, không bịa dữ liệu |

### 4.6.2 Cấu hình và chi phí

| Chỉ số | Giá trị mặc định |
|---|---:|
| Model | `qwen2.5:3b` |
| Temperature | `0.2` |
| `num_predict` | `300` |
| Timeout sinh văn bản | tối đa 120 giây |
| Timeout planner | tối đa 5 giây |
| Keep alive | `10m` |
| Chi phí API | `0 USD`, vì Ollama chạy local |

API chatbot trả `llm_metrics` gồm `latency_ms`, `prompt_tokens`, `output_tokens`,
`total_tokens`, thời gian load/eval, model, temperature và `cost_usd`. Token lấy
từ `prompt_eval_count` và `eval_count` của Ollama. Với fallback local, token là
`null`, chi phí là `0` và `metric_source` là `local_fallback`.

Khi nghiệm thu nên chạy tối thiểu 15 câu hỏi, ghi latency trung bình và p95,
tỷ lệ đúng scope, tỷ lệ fallback, lỗi JSON và số câu trả lời không khớp backend.
Token là chỉ số tải và hiệu năng, không phải chi phí tiền thật khi chạy local.

## 4.7 Lệnh lặp lại

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate_detection.py --split validation
.\.venv\Scripts\python.exe scripts/evaluate_detection.py --split test
.\.venv\Scripts\python.exe scripts/evaluate_rag.py
```

## 4.8 Tiêu chí nghiệm thu

- Test regression xanh trên máy sạch và CI.
- API trả đúng schema, status code và phạm vi lọc.
- Dashboard có loading, empty, error và dữ liệu hợp lệ.
- Operational incident đạt KPI locked test.
- Không có cảnh báo trùng sau khi đồng bộ lặp lại.
- AI có nguồn, giới hạn và không điều khiển thiết bị.
- Bộ câu hỏi AI có bằng chứng về scope, latency, token và fallback.

## 4.9 Kiểm thử lỗi cảm biến

- Bản ghi có `sensor_status` khác `OK` không tạo `AC_WASTE`, `LIGHT_WASTE` hoặc
  `AFTER_HOURS`, kể cả khi `occupancy_count = 0` và thiết bị đang bật.
- Các bản ghi lỗi liên tiếp được gom thành `SENSOR_FAULT`.
- KPI năng lượng và hiện diện chỉ dùng bản ghi có `sensor_status = OK`.
- Cảnh báo `SENSOR_FAULT` yêu cầu người vận hành kiểm tra cảm biến trước khi
  kết luận có lãng phí năng lượng.
