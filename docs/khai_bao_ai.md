# Khai báo AI-assisted và LLM cục bộ

## Phạm vi

SCEMS dùng LLM cục bộ Ollama như một lớp hỗ trợ tóm tắt báo cáo tuần và giải
thích cảnh báo. LLM không tạo dữ liệu sensor, không quyết định KPI và không
điều khiển điều hòa, đèn hoặc thiết bị điện.

## Cách triển khai

- Module: `app/llm.py`.
- Endpoint: `POST /api/assistant/weekly-summary`,
  `POST /api/assistant/alert-explanation` và `GET /api/assistant/status`.
- Backend đưa metric/cảnh báo đã tính vào prompt; client không gửi prompt tùy ý.
- Prompt có bốn phần: vai trò, nguồn/ngữ cảnh, định dạng đầu ra và ràng buộc.
- Temperature mặc định `0.2` vì tác vụ cần ổn định, không cần sáng tạo.
- Timeout và số token đầu ra bị giới hạn.

## Kiểm tra trạng thái Ollama

`GET /api/assistant/status` (quyền `operator` hoặc `admin`) cho biết trợ lý
đang dùng Ollama thật hay sẽ trả fallback. Endpoint chỉ gọi `GET /api/tags` của
Ollama để lấy danh sách model, không gọi model sinh văn bản và luôn trả HTTP 200.
Thời gian chờ khi kiểm tra tối đa 2 giây, kể cả khi timeout sinh văn bản dài hơn.

Ví dụ khi sẵn sàng:

```json
{
  "status": "ready",
  "ollama_running": true,
  "model": "qwen2.5:3b",
  "model_available": true,
  "timeout_seconds": 8.0,
  "reason": null
}
```

| Trường | Ý nghĩa |
|---|---|
| `status` | `ready` nếu Ollama chạy và có model; ngược lại `fallback`. |
| `ollama_running` | Ollama có phản hồi `GET /api/tags` hay không. |
| `model` | Giá trị `SCEMS_LLM_MODEL` (mặc định `qwen2.5:3b`). |
| `model_available` | Model đã được `ollama pull` hay chưa. Tên không có tag được hiểu là `:latest`. |
| `timeout_seconds` | Timeout sinh văn bản hiện tại (`SCEMS_LLM_TIMEOUT_SECONDS`, giới hạn 0.5–30 giây). |
| `reason` | Lý do khi `status=fallback`; `null` khi `ready`. |

| Tình huống | `status` | `ollama_running` | `model_available` | `reason` |
|---|---|---|---|---|
| Ollama chạy, có model | `ready` | `true` | `true` | `null` |
| Ollama tắt/không kết nối được | `fallback` | `false` | `false` | `Ollama is not reachable` |
| Ollama chạy, thiếu model | `fallback` | `true` | `false` | `Model '<tên>' is not installed in Ollama` |

Endpoint không trả `OLLAMA_BASE_URL` để tránh lộ địa chỉ nội bộ.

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
- Kiểm tra `GET /api/assistant/status` cho ba trường hợp: Ollama đang chạy,
  Ollama tắt và model không tồn tại (giả lập `urlopen`, không cần Ollama).

## Giới hạn và trách nhiệm

LLM có thể diễn giải sai hoặc sinh văn bản không phù hợp; output chỉ là khuyến
nghị và phải đối chiếu với JSON/API. Các thao tác ghi hoặc điều khiển thiết bị
không được expose cho model. Kết quả trên Dataset V1.0 phải được gắn nhãn
`[MÔ PHỎNG]`.

## AI hỗ trợ quá trình phát triển

AI được dùng để hỗ trợ phác thảo module, prompt, test và tài liệu. Nhóm kiểm tra
lại source, chạy pytest và chịu trách nhiệm quyết định cuối cùng về kiến trúc,
an toàn, giới hạn và nội dung nộp bài.
