# Cập nhật trạng thái truy vết — 08/12/2026

Tài liệu này bổ sung trạng thái mới nhất cho `docs/requirement_traceability.md`.
Khi chốt hồ sơ nộp, gộp các dòng này vào bảng chính để tránh hai nguồn trạng
thái khác nhau.

| Mục | Trạng thái hiện tại | Bằng chứng | Việc còn lại |
|---|---|---|---|
| F1 | Đạt một phần | Dataset, schema và query theo phòng/thời điểm | Chưa có MQTT/ingestion runtime độc lập |
| F2 | Đạt một phần | Waste rules, median/MAD baseline, evaluator | Sensor drift và test split cần chốt |
| F3 | Đạt một phần | Alert lifecycle, API PATCH, governance docs | Dedup/rate-limit và tích hợp tạo alert còn giới hạn |
| F4 | Đạt một phần | Dashboard overview, API reports | Frontend teammate đang bổ sung room/anomaly/AI/automation flows |
| F5 | Đạt một phần | `docs/chi_so.md`, `docs/roi.md` | Cần chốt số liệu/giả định và evidence trong báo cáo |
| M1 | Đạt | `app/llm.py`, structured prompt, fallback, tests, live smoke test | Không bắt buộc chat UI trong scope hiện tại |
| M2 | Đạt cơ bản | FastAPI, SQLite, `/docs`, dashboard, HTTP validation | Regression UI và API contract review cuối kỳ |
| M3 | Đạt cơ bản | `spec.md`, SRS, 77 tests, boundary tests | Bổ sung concurrency/rejectable evidence nếu yêu cầu rubric |
| M4 | Đạt | PR workflow, CI, AGENTS, protected `main`, review | Lưu link/screenshot evidence vào hồ sơ nộp |
| M5 | Đạt cơ bản | Dataset card, quality checks, metric contract | Hoàn thiện hand-check SQL và chart evidence |
| M6 | Đạt cơ bản | Governance, privacy, retention, owner, fairness, incident, ROI | Reviewer xác nhận các giả định trước release |
| M8 | Đạt | Allowlist, confirmation gate, audit log, 10 evaluation tasks | Theo dõi lỗi khi frontend tích hợp |
| M9 | Đạt cơ bản | Weekly automation, run log, idempotency, retry tests | Scheduler production và drift chưa nằm trong scope |
| M10 | Chưa đạt | Storyboard/prototype materials | Quay video demo, phụ đề và kiểm tra đầu ra |

## Kết luận

Backend, AI, CI/CD và governance đã có nền tảng tốt. Hạng mục rủi ro trước
release là hoàn thiện frontend theo đúng API hiện có, chốt evidence cho M3/M5,
và thực hiện M10. Không nên tuyên bố dự án đã hoàn tất chỉ dựa trên số test
đạt; cần kiểm tra demo end-to-end và tài liệu nộp.
