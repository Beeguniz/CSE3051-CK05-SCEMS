"""Persistence helpers for automation run state and idempotency."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.db import get_connection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_tables() -> None:
    """Create automation tables for an existing database during migration."""
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS weekly_reports (
                report_id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_type TEXT NOT NULL CHECK (report_type = 'WEEKLY'),
                period_start TEXT NOT NULL,
                period_end TEXT NOT NULL,
                building_id TEXT,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (report_type, period_start, building_id),
                FOREIGN KEY (building_id) REFERENCES buildings(building_id)
            );
            CREATE TABLE IF NOT EXISTS automation_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_name TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL CHECK (status IN ('RUNNING', 'COMPLETED', 'FAILED')),
                report_id INTEGER,
                started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                finished_at TEXT,
                error_message TEXT,
                FOREIGN KEY (report_id) REFERENCES weekly_reports(report_id)
            );
            CREATE INDEX IF NOT EXISTS idx_automation_runs_job_status
            ON automation_runs(job_name, status, started_at);
            """
        )


def get_run(idempotency_key: str) -> dict[str, Any] | None:
    ensure_tables()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM automation_runs WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
    return dict(row) if row else None


def start_or_reuse(job_name: str, idempotency_key: str) -> tuple[dict[str, Any], bool]:
    """Atomically claim a run; return (run, is_new)."""
    ensure_tables()
    with get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT * FROM automation_runs WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if row and row["status"] in {"RUNNING", "COMPLETED"}:
            return dict(row), False
        if row:
            conn.execute(
                """UPDATE automation_runs
                   SET job_name = ?, status = 'RUNNING', report_id = NULL,
                       started_at = ?, finished_at = NULL, error_message = NULL
                   WHERE idempotency_key = ?""",
                (job_name, _now(), idempotency_key),
            )
        else:
            conn.execute(
                """INSERT INTO automation_runs
                   (job_name, idempotency_key, status, started_at)
                   VALUES (?, ?, 'RUNNING', ?)""",
                (job_name, idempotency_key, _now()),
            )
        created = conn.execute(
            "SELECT * FROM automation_runs WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
    return dict(created), True


def complete_run(run_id: int, report_id: int) -> None:
    with get_connection() as conn:
        conn.execute(
            """UPDATE automation_runs
               SET status = 'COMPLETED', report_id = ?, finished_at = ?, error_message = NULL
               WHERE run_id = ?""",
            (report_id, _now(), run_id),
        )


def fail_run(run_id: int, error_message: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """UPDATE automation_runs
               SET status = 'FAILED', finished_at = ?, error_message = ?
               WHERE run_id = ?""",
            (_now(), error_message[:1000], run_id),
        )


def save_report(
    report_type: str,
    period_start: str,
    period_end: str,
    building_id: str | None,
    payload: dict[str, Any],
) -> int:
    ensure_tables()
    with get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO weekly_reports
               (report_type, period_start, period_end, building_id, payload_json)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(report_type, period_start, building_id)
               DO UPDATE SET period_end = excluded.period_end,
                             payload_json = excluded.payload_json,
                             created_at = CURRENT_TIMESTAMP""",
            (report_type, period_start, period_end, building_id, json.dumps(payload, ensure_ascii=False)),
        )
        if cursor.lastrowid:
            return int(cursor.lastrowid)
        row = conn.execute(
            """SELECT report_id FROM weekly_reports
               WHERE report_type = ? AND period_start = ?
                 AND building_id IS ?""",
            (report_type, period_start, building_id),
        ).fetchone()
        return int(row["report_id"])


def get_report(report_id: int) -> dict[str, Any] | None:
    ensure_tables()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM weekly_reports WHERE report_id = ?", (report_id,)
        ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["payload"] = json.loads(result.pop("payload_json"))
    return result
