from app.automation import run_log
from app.automation.weekly_report import run_weekly_report
from conftest import auth_headers


def test_weekly_report_is_idempotent(test_database, monkeypatch):
    from app.automation import weekly_report as job

    calls = []

    def fake_report(week_start, building_id):
        calls.append((week_start, building_id))
        return {
            "period": {"start_time": week_start, "building_id": building_id},
            "energy": {"total_energy_kwh": 10},
            "is_simulated_data": True,
        }

    monkeypatch.setattr(job, "weekly_report", fake_report)
    first = run_weekly_report("2026-11-23T00:00:00+07:00", "B001")
    second = run_weekly_report("2026-11-23T00:00:00+07:00", "B001")

    assert first["status"] == "completed"
    assert second["status"] == "skipped"
    assert second["reason"] == "already_completed"
    assert len(calls) == 1
    with run_log.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM weekly_reports").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM automation_runs").fetchone()[0] == 1


def test_failed_weekly_report_can_retry(test_database, monkeypatch):
    from app.automation import weekly_report as job

    calls = {"count": 0}

    def flaky_report(week_start, building_id):
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("temporary failure")
        return {"period": {"start_time": week_start}, "is_simulated_data": True}

    monkeypatch.setattr(job, "weekly_report", flaky_report)
    try:
        run_weekly_report("2026-11-23T00:00:00+07:00")
    except RuntimeError:
        pass
    result = run_weekly_report("2026-11-23T00:00:00+07:00")

    assert result["status"] == "completed"
    assert calls["count"] == 2


def test_automation_endpoint_returns_validation_error(test_database):
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    response = client.post(
        "/api/automation/weekly-report",
        json={"week_start": "not-a-date"},
        headers=auth_headers(),
    )
    assert response.status_code == 422
