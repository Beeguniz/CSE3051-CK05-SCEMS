# 1. SRS va dac ta SCEMS

## 1.1 Muc tieu

SCEMS la he thong ho tro ra quyet dinh ve nang luong, hien dien, lang phi va
canh bao van hanh trong khuon vien. Du lieu hien tai la IoT mo phong; he thong
khong tu dong dieu khien dieu hoa, den hoac thiet bi dien vat ly.

## 1.2 Pham vi

- Dashboard phan tich toa nha, phong, nang luong, hien dien, lang phi va alert.
- FastAPI cung cap API va OpenAPI tai `/docs`.
- Detector gom `AC_WASTE`, `LIGHT_WASTE`, `AFTER_HOURS`, `POWER_SPIKE`.
- Bao cao tuan, automation idempotent va local AI tro ly.
- M7 retrieval, M8 safe agent va M9 detection/automation.

Khong thu thap danh tinh ca nhan, khong dung MQTT that va khong dieu khien thiet
bi. M10 video/slide la tai san nop rieng, khong commit vao code PR.

## 1.3 Vai tro va phan quyen

| Vai tro | Quyen |
|---|---|
| `viewer` | Chi xem dashboard, API GET, bao cao va AI explanation |
| `operator` | Quyen viewer va xac nhan/giai quyet alert duoc phep |
| `admin` | Quyen operator va cau hinh/quan tri |

Viewer khong duoc cap nhat alert, dong bo detector hoac goi thao tac operator.

## 1.4 Yeu cau chuc nang

- `GET /health` tra trang thai ung dung.
- `GET /api/buildings` va `/api/buildings/{building_id}` tra danh muc toa nha.
- `/api/energy/summary`, `/daily`, `/rooms`, `/buildings` tra phan tich nang luong.
- `/api/occupancy/summary` tra hien dien theo lich.
- `/api/waste/events`, `/summary`, `/rooms`, `/buildings` tra detection.
- `/api/alerts`, `/api/alerts/{id}`, `/summary` va PATCH/POST quan ly vong doi alert.
- `/api/reports/weekly` va `/api/automation/weekly-report` tao bao cao tuan.
- `/api/assistant/chat`, `/api/assistant/weekly-summary` va readiness endpoint
  phuc vu local AI/fallback.

Vong doi alert:

```text
OPEN -> ACKNOWLEDGED -> RESOLVED
```

## 1.5 Yeu cau phi chuc nang

- SQL dung parameter binding.
- Test dung database tam, khong sua `data/scems.db`.
- Khong commit secret, `.env`, `.venv`, password hoac du lieu ca nhan.
- CI phai chay test tren Pull Request.
- Dashboard phai co loading, empty, unavailable va error state.
- AI chi ho tro quyet dinh, khong duoc tu y ghi hoac dieu khien thiet bi.

## 1.6 Tieu chi chap nhan

- Dashboard va `/docs` chay duoc tu repository sach.
- Pytest va CI xanh.
- Dataset audit dat 25/25 checks.
- Operational incident la KPI canh bao duy nhat khi ban giao: test locked F1
  89.89%, precision 81.63%, recall 100%.
- Ollama co structured response; khi khong co Ollama phai co fallback an toan.
- M10 video va slide duoc nop rieng.
