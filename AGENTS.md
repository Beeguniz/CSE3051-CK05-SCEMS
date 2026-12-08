# Quy tắc làm việc trong SCEMS

## Mục tiêu

SCEMS là hệ thống quản lý năng lượng và tiện nghi tòa nhà dùng dữ liệu IoT mô
phỏng. Mọi thay đổi phải có bằng chứng kiểm tra được và phải giữ được khả năng
chạy lại từ repository sạch.

## Cấu trúc

- `app/`: API, database, query và detection.
- `web/`: dashboard tĩnh được FastAPI phục vụ.
- `data/`: dataset và database; không thay đổi dữ liệu production tùy tiện.
- `scripts/`: sinh, nạp, kiểm tra và đánh giá dữ liệu.
- `tests/`: test pytest dùng database tạm.
- `docs/`: đặc tả, metric, đánh giá, quản trị và hướng dẫn.

## Quy trình thay đổi

1. Tạo issue có tiêu chí hoàn thành.
2. Tạo branch từ `main` theo dạng `feat/...`, `fix/...`, `test/...` hoặc `docs/...`.
3. Viết hoặc cập nhật test cho hành vi mới.
4. Chạy `python -m pytest -q`.
5. Mở PR nhỏ, dưới 200 dòng nếu có thể, theo mẫu năm mục.
6. Chờ CI xanh và ít nhất một người khác review trước khi merge.

## Ràng buộc kỹ thuật

- Không push trực tiếp vào `main`.
- Không sửa test cũ để làm CI xanh.
- Test phải dùng database tạm; không reset hoặc ghi vào `data/scems.db`.
- SQL phải dùng parameter binding.
- Không commit `.env`, API key, password, `.venv`, database hoặc dữ liệu cá nhân.
- Không dùng ground truth để tạo kết quả vận hành hoặc chọn ngưỡng sau khi đã xem test.
- LLM không được trực tiếp điều khiển thiết bị điện.
- Mọi thao tác ghi do AI đề xuất phải qua bước xác nhận trong application code.

## Khi dùng AI hỗ trợ

PR phải ghi rõ công cụ AI, phần được giữ lại và cách người viết đã kiểm tra.
Người mở PR phải giải thích được các hàm và quyết định kỹ thuật trong phần mình
thay đổi.

## Kiểm tra trước khi hoàn thành

```powershell
python -m pytest -q
git diff --check
git status --short
```

CI là cổng bắt buộc. Không coi một thay đổi là hoàn thành chỉ vì chạy được trên
máy cá nhân.
