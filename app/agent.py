"""Allowlisted SCEMS tools with explicit confirmation for writes."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable

from app import db as db_module
from app.queries import alert_queries, energy_queries
from app.reports import weekly_report


READ_TOOLS = {"energy_summary", "weekly_report", "list_alerts"}
WRITE_TOOLS = {"update_alert_status"}
MAX_TOOL_CALLS_PER_REQUEST = 1


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_tables() -> None:
    with db_module.get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agent_tool_calls (
                call_id INTEGER PRIMARY KEY AUTOINCREMENT,
                tool_name TEXT NOT NULL,
                arguments_json TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('EXECUTED', 'PENDING_CONFIRMATION', 'REJECTED', 'FAILED')),
                confirmation_required INTEGER NOT NULL CHECK (confirmation_required IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                error_message TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_agent_tool_calls_created
            ON agent_tool_calls(created_at, tool_name);
            """
        )


def _log(
    tool_name: str,
    arguments: dict[str, Any],
    status: str,
    confirmation_required: bool,
    error_message: str | None = None,
) -> int:
    ensure_tables()
    with db_module.get_connection() as conn:
        cursor = conn.execute(
            """INSERT INTO agent_tool_calls
               (tool_name, arguments_json, status, confirmation_required, created_at, error_message)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                tool_name,
                json.dumps(arguments, ensure_ascii=False, sort_keys=True, default=str),
                status,
                int(confirmation_required),
                _now(),
                error_message,
            ),
        )
        return int(cursor.lastrowid)


def _validate_arguments(tool_name: str, arguments: dict[str, Any]) -> None:
    allowed = {
        "energy_summary": {"start_time", "end_time"},
        "weekly_report": {"week_start", "building_id"},
        "list_alerts": {"status", "severity", "limit", "offset"},
        "update_alert_status": {"alert_id", "status"},
    }.get(tool_name)
    if allowed is None:
        raise ValueError(f"Unknown tool: {tool_name}")
    unknown = set(arguments) - allowed
    if unknown:
        raise ValueError(f"Unknown arguments for {tool_name}: {sorted(unknown)}")


def _read_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    if tool_name == "energy_summary":
        return energy_queries.get_energy_summary(
            arguments.get("start_time"), arguments.get("end_time")
        )
    if tool_name == "weekly_report":
        if not arguments.get("week_start"):
            raise ValueError("week_start is required")
        return weekly_report(arguments["week_start"], arguments.get("building_id"))
    return alert_queries.get_all_alerts(
        arguments.get("status"),
        arguments.get("severity"),
        arguments.get("limit", 100),
        arguments.get("offset", 0),
    )


def run_tool(
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    *,
    confirm: bool = False,
) -> dict[str, Any]:
    """Run one allowlisted tool, requiring confirmation for writes."""
    arguments = arguments or {}
    try:
        _validate_arguments(tool_name, arguments)
    except ValueError as exc:
        call_id = _log(tool_name, arguments, "REJECTED", tool_name in WRITE_TOOLS, str(exc))
        raise ValueError(f"{exc} (call_id={call_id})") from exc

    if tool_name in WRITE_TOOLS and not confirm:
        call_id = _log(tool_name, arguments, "PENDING_CONFIRMATION", True)
        return {
            "status": "pending_confirmation",
            "call_id": call_id,
            "tool": tool_name,
            "arguments": arguments,
            "message": "Explicit confirmation is required before the write operation.",
        }

    try:
        if tool_name in READ_TOOLS:
            result = _read_tool(tool_name, arguments)
        elif tool_name == "update_alert_status":
            result = alert_queries.update_alert_status(
                arguments.get("alert_id"), arguments.get("status")
            )
        else:
            raise ValueError(f"Unknown tool: {tool_name}")
    except Exception as exc:
        call_id = _log(tool_name, arguments, "FAILED", tool_name in WRITE_TOOLS, str(exc))
        raise

    call_id = _log(tool_name, arguments, "EXECUTED", tool_name in WRITE_TOOLS)
    return {"status": "executed", "call_id": call_id, "tool": tool_name, "result": result}
