# SCEMS — Smart Campus Energy Management System

SCEMS là hệ thống phân tích năng lượng, occupancy và sự kiện lãng phí cho
giảng đường. Đây là hệ thống hỗ trợ quyết định: dữ liệu detector, AI và ROI
phải được đối chiếu trước khi đưa ra quyết định vận hành.

## Chạy nhanh trên Windows

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000/dashboard/` để xem giao diện, `/docs` để thử API và
`/health` để kiểm tra service. Nếu port 8000 đã dùng, dừng server cũ hoặc
dùng `--port 8001` rồi mở URL mới.

## Chức năng chính

- Energy summary theo campus, building và room.
- Daily energy, occupancy, waste events và alert lifecycle.
- Detector `AC_WASTE`, `LIGHT_WASTE`, `AFTER_HOURS`, `POWER_SPIKE`.
- Weekly report có idempotency và audit run log.
- Local Ollama assistant với structured JSON và deterministic fallback.
- Allowlisted agent tools; thao tác ghi cần xác nhận rõ ràng.

## Kiểm tra chất lượng

```powershell
python -m pytest -q
git diff --check
```

Test không cần Ollama đang chạy và không được sửa database production. Dataset
và kiểm tra reproducibility xem tại `README_DATASET.md`.

## Tài liệu

- [Functional specification](spec.md)
- [SRS](docs/SRS.md)
- [Kiến trúc và ERD](docs/kien_truc.md)
- [Hướng dẫn triển khai](docs/huong_dan_trien_khai.md)
- [Hướng dẫn sử dụng](docs/huong_dan_su_dung.md)
- [Governance](docs/ho_so_quan_tri.md) và [ROI](docs/roi.md)
- [Agent tools](docs/agent.md) và [Automation](docs/automation.md)

## Quy trình đóng góp

Tạo branch riêng, thay đổi nhỏ theo một mục tiêu, chạy test local, mở PR vào
`main`, điền checklist, chờ CI xanh và reviewer approve. Không commit secret,
`.env`, `.venv`, database hoặc dữ liệu thật. Branch `main` được bảo vệ.
