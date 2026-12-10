# Hướng dẫn triển khai SCEMS

## 1. Chuẩn bị

- Windows 10/11 hoặc môi trường tương đương.
- Python 3.10+ và Git.
- Ollama là tuỳ chọn cho AI; hệ thống vẫn chạy được khi Ollama tắt nhờ
  deterministic fallback.

## 2. Cài đặt

```powershell
git clone <repository-url>
cd CSE3051-CK05-SCEMS
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

Nếu PowerShell chặn activate, gọi trực tiếp `.\.venv\Scripts\python.exe`.

## 3. Kiểm tra và chạy

```powershell
python -m pytest -q
python scripts/audit_dataset.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở dashboard tại `http://127.0.0.1:8000/dashboard/`, API docs tại
`http://127.0.0.1:8000/docs` và health check tại `http://127.0.0.1:8000/health`.

Nếu port 8000 đã được sử dụng, dừng process cũ hoặc chọn port khác rồi mở
đúng URL mới. Không chạy hai Uvicorn process trên cùng một port.

## 4. AI và automation

Ollama/model cục bộ là tuỳ chọn. Lần đầu nạp model có thể cần tối đa 120 giây;
có thể ghi đè bằng `SCEMS_LLM_TIMEOUT_SECONDS` trong khoảng 0.5–120 giây. Khi Ollama không khả dụng, kiểm tra
`status`, `source` và `limitations` trong response để nhận biết fallback.
Không commit token, `.env`, model hoặc dữ liệu riêng tư.

Weekly report nên được gọi bởi Task Scheduler/cron hoặc pipeline bên ngoài;
không tự tạo background thread khi import API. Chỉ chạy script automation sau
khi xác định ngày/tuần và database đích.

## 5. Quy trình release

Tạo branch tính năng, chạy test và `git diff --check`, mở PR vào `main`, chờ
CI xanh và reviewer approve. Chỉ merge khi branch protection cho phép. Sau
merge, checkout `main`, pull, chạy lại test và tạo tag/release theo checklist.
