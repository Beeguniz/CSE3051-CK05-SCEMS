# Release checklist — SCEMS v1.0

## Code and CI

- [ ] Branch chứa thay đổi đã mở PR, không commit trực tiếp vào `main`.
- [ ] `python -m pytest -q` xanh trên máy phát triển.
- [ ] CI xanh trên commit cuối của PR.
- [ ] Có ít nhất một reviewer approve.
- [ ] `git diff --check` không báo lỗi.

## Demo kỹ thuật

- [ ] Dashboard mở được và bộ lọc trả dữ liệu đúng.
- [ ] `/docs` hiển thị các endpoint chính.
- [ ] Weekly report chạy lần đầu và chạy lặp idempotent.
- [ ] AI Ollama chạy được hoặc fallback trả response có limitation.
- [ ] Agent read tool chạy được; write tool chưa confirm không làm thay đổi DB.
- [ ] Có ảnh/chụp màn hình cho các kết quả trên.

## Hồ sơ nộp

- [ ] SRS, `spec.md`, kiến trúc/ERD, API, schema và data card.
- [ ] Metrics/evaluation có trục, đơn vị và nguồn dữ liệu.
- [ ] Governance, privacy, retention, owner, fairness, incident và ROI.
- [ ] Dataset reproducible và quality checks.
- [ ] Hướng dẫn triển khai và sử dụng.
- [ ] Video 30–60 giây, phụ đề và quyền sử dụng nội dung.
- [ ] Slide tối đa 10 trang và bộ câu hỏi trả lời.
