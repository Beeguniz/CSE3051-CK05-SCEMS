# 6. Governance, ROI và truy vết

> Cập nhật bàn giao: ba lớp bảo mật gồm token/RBAC, HTTPS/security headers và MFA TOTP; secret, khóa TLS, mã MFA không được commit.

**Phiên bản:** 1.1
**Ngày cập nhật:** 15/12/2026
**Trạng thái:** Bản hiện hành dùng cho nghiệm thu

## 6.1 Khai báo AI

SCEMS dùng Ollama local như lớp hỗ trợ tóm tắt, giải thích alert và trả lời câu
hỏi về metrics. AI không thay thế người vận hành, không tự động điều khiển thiết
bị và mọi kết luận phải đối chiếu backend.

AI output phải công khai `status`, `source`, `model`, `llm_metrics` và
`limitations`. Khi Ollama không khả dụng, deterministic fallback được dùng và
không được trình bày như kết quả mô hình.

## 6.2 Phân quyền và an toàn

| Vai trò | Phạm vi |
|---|---|
| `viewer` | Chỉ xem dashboard, API GET, báo cáo và giải thích AI |
| `operator` | Quyền viewer và xác nhận/giải quyết cảnh báo được phép |
| `admin` | Quyền operator và cấu hình/quản trị hệ thống |

Viewer không được cập nhật trạng thái cảnh báo, đồng bộ detector hoặc gọi thao
tác operator/admin. Agent chỉ được gọi tool trong allowlist; write tool phải qua
`PENDING_CONFIRMATION` và xác nhận trong application code. SQL dùng parameter
binding và test không ghi database production.

## 6.3 Privacy và retention

Dataset hiện tại chỉ có occupancy theo phòng, không có tên, MSSV, hình ảnh hay
định danh cá nhân. Nếu đưa dữ liệu thật vào hệ thống, phải xác định chủ sở hữu,
mục đích, quyền truy cập, thời hạn lưu trữ, quy trình sự cố và đánh giá fairness.
Không đưa secret, API key, `.env`, `.venv` hoặc dữ liệu cá nhân vào repository.

## 6.4 Mô hình ROI

ROI chỉ là mô hình kịch bản trên dữ liệu mô phỏng. Báo cáo phải tách riêng:

- Lợi ích năng lượng giả định:
  `estimated_waste_kwh * verified_tariff_vnd_kwh`.
- Chi phí false positive và false negative.
- Chi phí triển khai, vận hành, bảo trì và xử lý alert.
- Khoảng thời gian hoàn vốn và điều kiện dừng hoặc không mở rộng.

```text
gross_benefit = verified_saved_kwh * verified_tariff
net_benefit = gross_benefit - operating_cost - incident_handling_cost
roi_percent = net_benefit / implementation_cost * 100
```

Giá điện, chi phí vận hành, mức tiết kiệm thực tế và chi phí xử lý cảnh báo phải
được xác minh trước quyết định đầu tư. Số liệu mô phỏng không được trình bày như
điện năng đã tiết kiệm ngoài thực tế.

## 6.5 Truy vết yêu cầu và minh chứng

| Nhóm | Bằng chứng |
|---|---|
| F1 | Dataset, schema, building/energy/occupancy queries |
| F2 | Waste rules, baseline, operational evaluator |
| F3 | Alert lifecycle, PATCH API, sync idempotency |
| F4 | Dashboard, filters, weekly report, AI summary |
| F5 | Metric contract, evaluator, ROI model |
| M1 | Ollama, structured output, readiness, fallback |
| M2 | FastAPI, SQLite, OpenAPI, frontend |
| M3 | SRS, tests, CI |
| M4 | GitHub PR, Actions, protected main |
| M5 | Dataset, dictionary, mapping, quality report |
| M6 | AI declaration, privacy, governance, ROI |
| M7 | Retrieval corpus, `app/rag.py`, tests |
| M8 | Allowlist, confirmation gate, audit log |
| M9 | Detector evaluator, weekly automation, idempotency |
| M10 | Video, slides và demo evidence nộp riêng |

## 6.6 Checklist bàn giao

- Main đã merge và CI xanh.
- ZIP source sạch, chạy được từ checkout mới.
- 6 tài liệu PDF/Word tương ứng với 6 file Markdown.
- Ảnh dashboard, Swagger, chatbot, fallback, role và alert.
- Video demo, slide và bộ câu hỏi bảo vệ.
- Không đưa `docs/quan_ly_nhom/` vào repository hoặc source ZIP.
- README ghi rõ cách cài đặt, chạy test, chạy server và giới hạn dữ liệu mô phỏng.
