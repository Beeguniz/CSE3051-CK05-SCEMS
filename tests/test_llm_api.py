from fastapi.testclient import TestClient

from app.main import app


def test_weekly_assistant_endpoint_uses_backend_report(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "weekly_report", lambda week_start, building_id: {"energy": {"total_energy_kwh": 4}})
    monkeypatch.setattr(main.llm, "generate_text", lambda task, context: {
        "status": "fallback",
        "source": "deterministic_template",
        "task": task,
        "context": context,
    })

    response = TestClient(app).post(
        "/api/assistant/weekly-summary",
        json={"week_start": "2026-12-07T00:00:00+07:00", "building_id": "B001"},
    )

    assert response.status_code == 200
    assert response.json()["context"]["energy"]["total_energy_kwh"] == 4


def test_alert_assistant_returns_404_for_unknown_alert(monkeypatch):
    from app import main

    monkeypatch.setattr(main.alert_queries, "get_alert_by_id", lambda alert_id: None)
    response = TestClient(app).post(
        "/api/assistant/alert-explanation", json={"alert_id": 999}
    )
    assert response.status_code == 404
