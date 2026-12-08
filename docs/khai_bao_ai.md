# Khai báo AI-assisted và LLM cục bộ

## Phạm vi

SCEMS dùng LLM cục bộ Ollama như một lớp hỗ trợ tóm tắt báo cáo tuần và giải
thích cảnh báo. LLM không tạo dữ liệu sensor, không quyết định KPI và không
điều khiển điều hòa, đèn hoặc thiết bị điện.

## Cách triển khai

- Module: `app/llm.py`.
- Endpoint: `POST /api/assistant/weekly-summary` và
  `POST /api/assistant/alert-explanation`.
- Backend đưa metric/cảnh báo đã tính vào prompt; client không gửi prompt tùy ý.
- Prompt có bốn phần: vai trò, nguồn/ngữ cảnh, định dạng đầu ra và ràng buộc.
- Temperature mặc định `0.2` vì tác vụ cần ổn định, không cần sáng tạo.
- Timeout và số token đầu ra bị giới hạn.

## Fallback

Nếu Ollama không khả dụng, API trả `status=fallback` và bản tóm tắt template
dựa trên số liệu backend. Fallback không thay giá trị thiếu bằng số 0 và ghi
rõ lý do/giới hạn.

## Kiểm chứng

Test không cần cài hoặc khởi động Ollama:

- Kiểm tra đủ bốn phần prompt.
- Kiểm tra số liệu backend xuất hiện trong context.
- Mô phỏng Ollama offline/timeout bằng exception.
- Kiểm tra fallback không tự tạo metric.
- Kiểm tra cấu hình mặc định an toàn.

## Giới hạn và trách nhiệm

LLM có thể diễn giải sai hoặc sinh văn bản không phù hợp; output chỉ là khuyến
nghị và phải đối chiếu với JSON/API. Các thao tác ghi hoặc điều khiển thiết bị
không được expose cho model. Kết quả trên Dataset V1.0 phải được gắn nhãn
`[MÔ PHỎNG]`.

## AI hỗ trợ quá trình phát triển

AI được dùng để hỗ trợ phác thảo module, prompt, test và tài liệu. Nhóm kiểm tra
lại source, chạy pytest và chịu trách nhiệm quyết định cuối cùng về kiến trúc,
an toàn, giới hạn và nội dung nộp bài.
