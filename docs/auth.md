# Đăng nhập và phân quyền SCEMS

SCEMS dùng tài khoản local cho bản demo. Mật khẩu được kiểm tra bằng PBKDF2-
HMAC-SHA256 và phiên đăng nhập là access token HMAC có thời hạn 8 giờ.

## Vai trò

| Vai trò | Quyền |
|---|---|
| `viewer` | Chỉ xem dashboard và các API GET |
| `operator` | Có toàn bộ quyền `viewer`, dùng chatbot/RAG, chạy weekly report, dùng agent và cập nhật cảnh báo |
| `admin` | Có toàn bộ quyền vận hành |

Các API GET KPI vẫn giữ khả năng đọc để dashboard tải nhanh. Những API AI/RAG
và API có tác động trạng thái yêu cầu Bearer token; API ghi yêu cầu vai trò
`operator` hoặc `admin`.

## Tài khoản demo

| Username | Password | Vai trò |
|---|---|---|
| `viewer` | `scems-viewer-demo` | Viewer |
| `operator` | `scems-operator-demo` | Operator |
| `admin` | `scems-admin-demo` | Admin |

Khi triển khai thật, bắt buộc đặt `SCEMS_AUTH_SECRET` và các biến
`SCEMS_*_PASSWORD`; không commit mật khẩu hoặc file `.env`.

## Kiểm tra nhanh

```powershell
$body = @{ username = "viewer"; password = "scems-viewer-demo" } | ConvertTo-Json
$login = Invoke-RestMethod -Uri http://127.0.0.1:8000/api/auth/login -Method Post `
  -ContentType application/json -Body $body
$headers = @{ Authorization = "Bearer $($login.access_token)" }
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/auth/me -Headers $headers
```
