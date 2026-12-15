# 3. Dataset va chat luong du lieu

## 3.1 Pham vi Dataset V1.0

- 3 toa nha, 30 phong.
- Mau sensor moi 5 phut.
- Thoi gian: 2026-10-05 den 2026-11-29.
- Du lieu co lich hoc, occupancy, AC, light, power va sensor issues mo phong.
- Du lieu test duoc tach theo thoi gian, khong random leak giua train/validation/test.

## 3.2 Ket qua audit

| Chi tieu | Gia tri |
|---|---:|
| Mau ky vong | 483,840 |
| Mau raw | 483,750 |
| Mau clean | 483,693 |
| Missing | 120 |
| Duplicate | 30 |
| Invalid | 27 |
| So checks dat | 25/25 |

Audit khong phat hien loi ve khoa duy nhat, phong/toa nha, bien nhi phan,
occupancy, energy conversion, timestamp nam tren luoi 5 phut, split thoi gian
hoac nhan ground truth roi vao feature runtime.

## 3.3 Tu dien truong chinh

| Nhom | Truong |
|---|---|
| Dinh danh | `building_id`, `room_id`, `timestamp` |
| Nang luong | `power_kw`, `energy_kwh` |
| Thiet bi | `ac_on`, `light_on` |
| Hien dien | `occupancy_count`, `expected_students`, `scheduled` |
| Chat luong | `sensor_status`, missing/duplicate/invalid records |
| Nhan offline | `event_type`, event interval, estimated waste |

Voi mau 5 phut: `energy_kwh = power_kw * 5 / 60`. Du lieu invalid/missing bi
loai khoi KPI, khong tu dong thay bang 0.

## 3.4 Gioi han

Dataset la mo phong, khong dai dien cho campus that. Occupancy la theo phong,
khong phai danh tinh ca nhan. Gia dien va chi phi ROI la gia dinh can xac minh
truoc khi ap dung thuc te.

Lenh lap lai:

```powershell
.\.venv\Scripts\python.exe scripts/kiem_tra_du_lieu.py
```
