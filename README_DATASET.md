# CK05 — SCEMS Dataset V1.0

Bộ dữ liệu mô phỏng độc lập, thiết kế theo yêu cầu CK05 của CSE3051. Không sao chép dự án mẫu. ZIP đầy đủ chứa dữ liệu đã sinh, script, cấu hình, Data Card, Data Dictionary và báo cáo chất lượng.

## 1. Sử dụng ngay (không cần Python)
Giải nén vào thư mục riêng trên ổ D. Dùng data/processed/cam_bien_clean.csv cho Backend/dashboard và các file train/validation/test cho AI; data/raw/cam_bien_raw.csv dành cho kiểm thử ingestion. Đọc docs/data_dictionary.md trước khi tạo database.

## 2. Tích hợp repository
Mở thư mục D:\CSE3051-CK05-SCEMS. Sao chép các thư mục con data, scripts, config, docs và tệp requirements-dataset.txt, README_DATASET.md vào repository. Nếu có tệp trùng tên, xem diff trước khi thay thế. Không thay README chính hoặc requirements.txt của dự án. Cấu hình JSON chứa seed và số sự kiện; bản V1 chỉ hỗ trợ 30 phòng, 8 tuần, 5 phút.

## 3. Chạy bằng PowerShell (tránh phụ thuộc VS Code extension)
```powershell
cd D:\CSE3051-CK05-SCEMS
$env:TEMP = 'D:\Temp'
$env:TMP = 'D:\Temp'
New-Item -ItemType Directory -Force D:\Temp | Out-Null
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements-dataset.txt
.\.venv\Scripts\python.exe scripts\kiem_tra_du_lieu.py
```
Nếu cần tái sinh: `.\.venv\Scripts\python.exe scripts\sinh_du_lieu.py` rồi chạy validator. Lệnh sinh sẽ ghi đè CSV cùng tên; sao lưu dữ liệu cần giữ trước khi chạy. Bảng giá điện là tài liệu tham chiếu cố định đi kèm, không do generator sinh. Bộ code-only có kèm bảng giá, không kèm các CSV lớn. Sau khi tái sinh, so sánh báo cáo với bản phát hành; thư viện/OS khác có thể làm khác kết quả số học nhỏ hoặc RNG.

## 4. Git workflow
Nên tạo branch `feat/dataset-v1`. Commit scripts, config, docs, requirements-dataset.txt, bảng giá và tập nhỏ; không commit raw/clean/splits/ground_truth dung lượng lớn, hoặc nhãn test nếu trưởng nhóm muốn giữ kín. Chèn các quy tắc dưới vào .gitignore hiện tại, không thay thế toàn bộ file. Đảm bảo .venv và .env đã được ignore.
```
data/raw/cam_bien_raw.csv
data/processed/*.csv
data/labels/*.csv
data/stress_test/*.csv
```
Chia sẻ ZIP dữ liệu riêng giữa các thành viên. TV1 giữ nhãn test trong bản riêng; TV3 không dùng nhãn test để chọn ngưỡng.

## 5. Bước tiếp theo
TV2 thiết kế SQLite và API ingestion từ schema; TV3 làm baseline/Isolation Forest; TV1 kiểm thử độc lập; TV4 dựng dashboard. Bộ dataset đạt kiểm tra cấu trúc, chưa phải hệ thống AI đã nghiệm thu.
