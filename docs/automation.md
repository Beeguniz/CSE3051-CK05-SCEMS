# Automation báo cáo tuần

## Luồng job

```mermaid
sequenceDiagram
    actor Scheduler as Scheduler/CLI/API
    participant Job as weekly_report job
    participant Log as automation_runs
    participant Report as weekly_reports
    participant Query as Query modules

    Scheduler->>Job: run(week_start, building_id)
    Job->>Log: claim idempotency_key
    alt COMPLETED hoặc RUNNING
        Log-->>Job: trạng thái hiện có
        Job-->>Scheduler: skipped, không tạo bản trùng
    else New/FAILED
        Job->>Query: tổng hợp báo cáo
        Query-->>Job: payload metric
        Job->>Report: upsert artifact theo kỳ/phạm vi
        Job->>Log: COMPLETED + report_id
        Job-->>Scheduler: completed
    end
```

## Chạy thủ công

```powershell
python scripts/run_weekly_report.py --week-start 2026-11-23T00:00:00+07:00 --building-id B001
```

Hoặc gọi `POST /api/automation/weekly-report` với body:

```json
{
  "week_start": "2026-11-23T00:00:00+07:00",
  "building_id": "B001"
}
```

## Idempotency

Job tạo key theo công thức:

```text
weekly:{period_start}:{building_id hoặc ALL}
```

Lần chạy đầu trả `status=completed` và lưu artifact vào `weekly_reports`. Gọi
lại cùng kỳ/phạm vi trả `status=skipped`, `reason=already_completed` và trả lại
artifact cũ. Không tạo bản ghi báo cáo thứ hai.

Nếu lần chạy trước bị lỗi, run chuyển sang `FAILED`. Lần gọi sau được phép retry
và cập nhật cùng run key; không tạo thêm job song song.

`app/automation/scheduler.py` chỉ cung cấp `run_once`. Ứng dụng web không tự
khởi tạo background thread khi import, tránh chạy trùng trong Uvicorn reload.

## Bằng chứng kiểm thử

- Chạy hai lần cùng input chỉ gọi tầng tổng hợp một lần.
- `weekly_reports` vẫn có một dòng.
- `automation_runs` vẫn có một dòng.
- Job `FAILED` có thể retry thành công.
- Database test là SQLite tạm, không sửa `data/scems.db`.
