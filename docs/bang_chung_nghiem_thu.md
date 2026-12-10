# Bảng bằng chứng nghiệm thu SCEMS

| Hạng mục | Tiêu chí | Kết quả hiện tại | Bằng chứng cần đính kèm | Người xác nhận |
|---|---|---|---|---|
| Test regression | Toàn bộ test xanh | 81 passed, 1 warning | Log pytest/CI | TV3 |
| Dashboard | KPI, biểu đồ, occupancy, waste, alerts | Đã chạy local | Ảnh dashboard + URL | TV4 |
| API | `/docs` và endpoint chính trả đúng status | Đã kiểm tra | Ảnh Swagger/log API | TV2 |
| Local LLM | Ollama trả structured JSON | Đã kiểm tra | Ảnh response `source=ollama` | TV3 |
| Fallback | Ollama tắt vẫn trả kết quả an toàn | Đã có test | Log fallback | TV3 |
| Chatbot | Câu hỏi đúng facts backend | Đã có backend verification | Ảnh câu hỏi/kết quả | TV3 + TV4 |
| Agent | Read allowlist và write confirmation | Đã có | Ảnh/API response + audit log | TV3 |
| Detection | AC/LIGHT/AFTER_HOURS/POWER_SPIKE | Đã có | Evaluation report | TV2 |
| Automation | Weekly report idempotent | Đã có | Log run đầu/lặp lại | TV2 |
| Dataset | Reproducible, quality checks | Đã có cơ bản | Data card + audit output | TV2 |
| Governance/ROI | Privacy, retention, owner, ROI | Đã có tài liệu | Link docs + review | TV1 |
| CI/CD | PR, CI xanh, review, protected main | Đã có | Link PR/ruleset | TV1 |
| Release | Video, slide, v1.0 package | Chưa chốt | Video/slide/tag | TV4 |

> Các con số và trạng thái phải cập nhật lại nếu thay đổi sau lần kiểm tra này.
