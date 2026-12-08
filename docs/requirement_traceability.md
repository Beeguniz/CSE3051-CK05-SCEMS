# Ma trận truy vết yêu cầu SCEMS
| Requirement | Nguồn | Hiện trạng/bằng chứng | Khoảng trống | Ưu tiên |
|---|---|---|---|---|
| F1 - Nhận/nạp dữ liệu theo phòng/thời điểm | Đề thi CK05, kế hoạch | Dataset, schema `sensor_readings`, query năng lượng và occupancy đã có | Chưa có luồng MQTT/ingestion runtime độc lập | P1 |
| F2 - Phát hiện lãng phí/bất thường | CK05, Buổi 13 | `app/queries/waste_queries.py`, evaluator, power baseline | Cần xác nhận test khóa và sensor drift | P0 |
| F3 - Cảnh báo ba lớp an toàn | Kế hoạch | Schema và vòng đời alert OPEN/ACKNOWLEDGED/RESOLVED, API PATCH | Chưa có governance one-pager và rate-limit/dedup đầy đủ | P0 |
| F4 - Dashboard/báo cáo tuần | CK05, kế hoạch | `web/`, FastAPI `/dashboard/`, `/api/reports/weekly` | Cần kiểm tra demo end-to-end và tài liệu người dùng | P0 |
| F5 - ROI sau chi phí báo nhầm | CK05, Buổi 12 | Metric contract và evaluation đã nêu false alarms | Chưa có `docs/roi.md`, cost model và stop criteria | P0 |
| M1 - LLM cục bộ | Kế hoạch, Buổi 5 | Chưa có module Ollama/prompt bốn phần | Chưa triển khai fallback và test model lỗi | P0 |
| M2 - Web/API/CSDL | Kế hoạch | FastAPI, SQLite schema, `/docs`, HTTP validation, dashboard | Cần kiểm tra CORS cấu hình và tài liệu API đầy đủ | P0 |
| M3 - Specification/testing | Kế hoạch | 51 test hiện có; có test API/query/detection | SRS/spec chính thức và test concurrent/rejectable cần chốt | P0 |
| M4 - GitHub/PR/CI | Kế hoạch, thực hành | Workflow PR, template, AGENTS.md, ruleset bảo vệ main | Cần lưu bằng chứng review/merge và chia PR hợp lý | P0 |
| M5 - Dataset/metrics | Kế hoạch, Buổi 8 | Data Card, dictionary, mapping, quality report, `docs/chi_so.md` | Cần hoàn tất SQL kiểm chứng bằng tay và biểu đồ có n | P1 |
| M6 - Governance/ROI | Kế hoạch | Chưa có hồ sơ governance và ROI hoàn chỉnh | Privacy, retention, owner, fairness, incident, stop criteria | P0 |
| M8 - Agent dùng công cụ | Kế hoạch | `app/agent.py`, allowlisted read tools, pending write confirmation, `agent_tool_calls`, tests | Cần chạy bộ đánh giá 10 nhiệm vụ đầy đủ trước release | P1 |
| M9 - Detection/automation | Kế hoạch, Buổi 9/13 | Detector, evaluator và weekly report endpoint đã có | Drift, scheduler, run log, idempotency, test split khóa | P0 |
| M10 - Video đa phương tiện | Kế hoạch | Có nội dung/storyboard từ PR prototype | Cần video 30-60 giây, phụ đề, quyền tài sản và kiểm tra đầu ra | P1 |
| Lesson 8 - metric contract | Tài liệu thực hành | `docs/chi_so.md` | Cần bổ sung các truy vấn kiểm chứng/tính tay làm bằng chứng | P1 |
| Lesson 9 - automation | Tài liệu thực hành | Endpoint báo cáo tuần là nền tảng | Chưa có scheduler/run log/idempotency | P0 |
| Lesson 12 - ROI | Tài liệu thực hành | Có dữ liệu tariff và metric detection | Chưa có mô hình chi phí FP/FN, confidence interval, stop rule | P0 |
| Lesson 13 - anomaly/drift | Tài liệu thực hành | Waste rules và robust baseline POWER_SPIKE | Chưa có detector drift riêng và đánh giá test độc lập hoàn chỉnh | P0 |
