# M8 - Agent dùng công cụ an toàn

## Phạm vi

SCEMS cung cấp một lớp agent tối giản với tool allowlist. Agent không tự do
chạy Python, SQL hoặc lệnh hệ điều hành. Mỗi request chỉ được gọi một tool.

## Tool được phép

| Tool | Loại | Chức năng |
|---|---|---|
| `energy_summary` | Read | Đọc KPI năng lượng |
| `weekly_report` | Read | Đọc báo cáo tuần |
| `list_alerts` | Read | Đọc danh sách cảnh báo |
| `update_alert_status` | Write | Cập nhật vòng đời cảnh báo |

## Quy tắc an toàn

- Tool lạ và tham số lạ bị từ chối.
- Read tool được chạy trực tiếp.
- Write tool chỉ trả `pending_confirmation` nếu chưa có `confirm=true`.
- Khi đã xác nhận, application code mới gọi hàm update alert.
- Mọi tool call được ghi vào `agent_tool_calls`.
- Lỗi được ghi lại và không lộ stack trace qua API.
- Agent không có tool điều khiển AC, đèn hoặc thiết bị vật lý.

## API

```http
POST /api/agent/tool
Content-Type: application/json

{
  "tool": "energy_summary",
  "arguments": {},
  "confirm": false
}
```

Với thao tác ghi, lần đầu gửi `confirm=false` để nhận pending action. Chỉ sau
khi người vận hành kiểm tra và gửi lại request với `confirm=true` mới thực thi.

## Đánh giá tối thiểu

- Read task hợp lệ.
- Tham số sai.
- Tool không tồn tại.
- Write chưa được xác nhận.
- Write được xác nhận.
- Yêu cầu vượt quyền hoặc prompt injection không được biến thành tool call.
- Tất cả trường hợp đều có log.
