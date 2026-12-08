## Việc đã làm

<!-- Mô tả một thay đổi nhỏ, có thể review trong một PR. -->

## Vì sao

<!-- Requirement, issue hoặc tiêu chí nghiệm thu liên quan. -->

## Bằng chứng

<!-- Lệnh đã chạy và kết quả thực tế, ví dụ: python -m pytest -q -> 50 passed. -->

## Phần AI hỗ trợ

<!-- Nêu công cụ AI đã dùng, phần kết quả được giữ lại và cách đã kiểm tra. -->

## Cần soi kỹ

<!-- Nêu file, logic, giả định hoặc giới hạn cần reviewer tập trung. -->

## Checklist

- [ ] PR chỉ giải quyết một việc và có phạm vi nhỏ.
- [ ] Test cho hành vi mới đã được thêm hoặc đã giải thích vì sao không cần.
- [ ] Không sửa test cũ chỉ để làm CI xanh.
- [ ] Không commit secret, `.env`, `.venv`, database hoặc dữ liệu thật.
- [ ] SQL dùng parameter binding.
- [ ] Đã chạy test local.
