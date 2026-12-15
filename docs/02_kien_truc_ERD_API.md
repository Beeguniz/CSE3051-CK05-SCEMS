# 2. Kien truc, ERD va API

## 2.1 Kien truc tong the

```text
Browser
  -> FastAPI routes
      -> Query services
          -> SQLite data/scems.db
      -> Detector / evaluator
      -> Weekly report / automation
      -> Ollama optional + deterministic fallback
```

Frontend la HTML/CSS/JavaScript duoc FastAPI phuc vu tai `/dashboard/`.
Backend doc du lieu van hanh tu `sensor_readings`; ground truth chi dung trong
offline evaluator.

## 2.2 Mo hinh du lieu

| Bang | Vai tro | Khoa chinh/tieu bieu |
|---|---|---|
| `buildings` | Danh muc toa nha | `building_id` |
| `rooms` | Phong thuoc toa nha | `room_id`, `building_id` |
| `schedules` | Lich hoc va expected occupancy | `schedule_id`, `room_id` |
| `sensor_readings` | Mau nang luong, thiet bi, hien dien | `reading_id`, `room_id`, `timestamp` |
| `ground_truth_events` | Nhan offline evaluation | `event_id`, `room_id`, `event_type` |
| `alerts` | Canh bao van hanh | `alert_id`, `room_id`, `status` |
| `weekly_reports` | Artifact bao cao tuan | `report_id`, `idempotency_key` |
| `automation_runs` | Log automation | `run_id`, `idempotency_key`, `status` |

Quan he chinh: building 1-n rooms; room 1-n schedules, readings, alerts va
events; weekly report/automation run duoc khoa boi idempotency key.

## 2.3 API chinh

| Nhom | Endpoint |
|---|---|
| Health | `GET /health` |
| Buildings | `GET /api/buildings`, `GET /api/buildings/{id}` |
| Energy | `/api/energy/summary`, `/daily`, `/rooms`, `/buildings` |
| Occupancy | `GET /api/occupancy/summary` |
| Waste | `/api/waste/events`, `/summary`, `/rooms`, `/buildings` |
| Alerts | `/api/alerts`, `/api/alerts/{id}`, `/summary`, POST/PATCH |
| Reports | `GET /api/reports/weekly` |
| Automation | `POST /api/automation/weekly-report` |
| Assistant | `/api/assistant/chat`, `/weekly-summary`, `/status` |
| Agent | `POST /api/agent/tool` voi allowlist va confirmation |

HTTP 200 cho doc/cap nhat thanh cong, 201 cho tao moi, 404 cho tai nguyen
khong ton tai, 409 cho xung dot vong doi/idempotency va 422 cho input sai.

## 2.4 An toan luong xu ly

- Viewer chi doc.
- Operator/admin moi duoc thay doi trang thai alert.
- Agent write tool chi tra pending action cho den khi co xac nhan ro rang.
- Dong bo detector la thao tac explicit va idempotent.
- Canh bao AC/LIGHT/AFTER_HOURS chong lan duoc gop thanh mot operational
  incident; POWER_SPIKE van duoc giu trong cung he quy chieu anomaly.

So do chi tiet co the xem tai `scems_detection_evaluation_flow.png`.
