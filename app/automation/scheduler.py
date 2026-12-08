"""Scheduler boundary for SCEMS automation.

The web process exposes a safe run-once function; an external scheduler may
call it later. No background thread is started during API import.
"""

from typing import Any

from app.automation.weekly_report import run_weekly_report


def run_once(week_start: str, building_id: str | None = None) -> dict[str, Any]:
    return run_weekly_report(week_start, building_id)
