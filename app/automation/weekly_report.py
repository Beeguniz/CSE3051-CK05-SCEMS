"""Idempotent weekly report job."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from app.automation import run_log
from app.reports import weekly_report


def _period(week_start: str) -> tuple[str, str]:
    try:
        start = datetime.fromisoformat(week_start)
    except ValueError as exc:
        raise ValueError("week_start must be ISO 8601") from exc
    return start.isoformat(), (start + timedelta(days=7)).isoformat()


def run_weekly_report(
    week_start: str,
    building_id: str | None = None,
) -> dict[str, Any]:
    period_start, period_end = _period(week_start)
    scope = building_id or "ALL"
    key = f"weekly:{period_start}:{scope}"
    run, is_new = run_log.start_or_reuse("weekly_report", key)
    if not is_new:
        if run["status"] == "COMPLETED" and run["report_id"]:
            report = run_log.get_report(int(run["report_id"]))
            return {
                "status": "skipped",
                "reason": "already_completed",
                "idempotency_key": key,
                "run_id": run["run_id"],
                "report": report,
            }
        return {
            "status": "skipped",
            "reason": "already_running",
            "idempotency_key": key,
            "run_id": run["run_id"],
        }

    try:
        payload = weekly_report(period_start, building_id)
        report_id = run_log.save_report(
            "WEEKLY", period_start, period_end, building_id, payload
        )
        run_log.complete_run(int(run["run_id"]), report_id)
        return {
            "status": "completed",
            "idempotency_key": key,
            "run_id": run["run_id"],
            "report_id": report_id,
            "report": run_log.get_report(report_id),
        }
    except Exception as exc:
        run_log.fail_run(int(run["run_id"]), str(exc))
        raise
