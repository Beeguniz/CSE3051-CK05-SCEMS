import sqlite3

import pytest

from app import agent


def test_read_tool_executes_and_logs(test_database):
    result = agent.run_tool("energy_summary", {})
    assert result["status"] == "executed"
    assert result["result"]["total_energy_kwh"] == 0
    with sqlite3.connect(test_database) as conn:
        assert conn.execute("SELECT status FROM agent_tool_calls").fetchone()[0] == "EXECUTED"


def test_write_tool_stays_pending_without_confirmation(test_database):
    result = agent.run_tool(
        "update_alert_status", {"alert_id": 1, "status": "ACKNOWLEDGED"}
    )
    assert result["status"] == "pending_confirmation"
    with sqlite3.connect(test_database) as conn:
        assert conn.execute("SELECT status FROM agent_tool_calls").fetchone()[0] == "PENDING_CONFIRMATION"


def test_confirmed_write_is_executed(test_database):
    with sqlite3.connect(test_database) as conn:
        conn.execute(
            """INSERT INTO alerts
               (room_id, event_type, start_time, severity, detected_by)
               VALUES (?, ?, ?, ?, ?)""",
            ("A101", "AC_WASTE", "2026-11-23T00:00:00+07:00", "LOW", "test"),
        )
        conn.commit()

    result = agent.run_tool(
        "update_alert_status",
        {"alert_id": 1, "status": "ACKNOWLEDGED"},
        confirm=True,
    )
    assert result["status"] == "executed"
    with sqlite3.connect(test_database) as conn:
        assert conn.execute("SELECT status FROM alerts WHERE alert_id = 1").fetchone()[0] == "ACKNOWLEDGED"


def test_unknown_tool_is_rejected_and_logged(test_database):
    with pytest.raises(ValueError, match="Unknown tool"):
        agent.run_tool("delete_database", {})
    with sqlite3.connect(test_database) as conn:
        assert conn.execute("SELECT status FROM agent_tool_calls").fetchone()[0] == "REJECTED"
