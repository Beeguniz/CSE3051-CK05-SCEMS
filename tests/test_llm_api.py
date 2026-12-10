from fastapi.testclient import TestClient
from conftest import auth_headers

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

    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/weekly-summary",
        json={"week_start": "2026-12-07T00:00:00+07:00", "building_id": "B001"},
    )

    assert response.status_code == 200
    assert response.json()["context"]["energy"]["total_energy_kwh"] == 4


def test_alert_assistant_returns_404_for_unknown_alert(monkeypatch):
    from app import main

    monkeypatch.setattr(main.alert_queries, "get_alert_by_id", lambda alert_id: None)
    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/alert-explanation", json={"alert_id": 999}
    )
    assert response.status_code == 404


def test_chat_answers_energy_question_from_backend(monkeypatch):
    from app import main

    monkeypatch.setattr(main.energy_queries, "get_energy_summary", lambda **filters: {
        "total_energy_kwh": 12.5,
        "average_power_kw": 1.2,
        "peak_power_kw": 3.4,
        "total_readings": 10,
    })
    monkeypatch.setattr(main.llm, "generate_text", lambda task, context: {
        "status": "fallback",
        "source": "deterministic_template",
        "summary": "12.5 kWh",
        "findings": [],
        "recommendations": [],
        "limitations": [],
    })

    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/chat",
        json={"question": "Tổng điện năng là bao nhiêu?"},
    )

    assert response.status_code == 200
    assert response.json()["topic"] == "energy"
    assert "12.5 kWh" in response.json()["answer"]["summary"]


def test_chat_rejects_question_outside_scems_scope():
    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/chat",
        json={"question": "Hãy kể một câu chuyện vui"},
    )

    assert response.status_code == 422


def test_chat_backend_verifies_waste_building_ranking(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "_cached_waste_summary", lambda *args: {
        "AC_WASTE": {"event_count": 2, "total_duration_minutes": 10, "excess_energy_kwh": 4},
        "LIGHT_WASTE": {"event_count": 1, "total_duration_minutes": 5, "excess_energy_kwh": 1},
    })
    monkeypatch.setattr(main, "get_waste_by_building", lambda *args: [
        {"building_id": "B003", "event_count": 3, "estimated_waste_kwh": 10.0},
        {"building_id": "B002", "event_count": 8, "estimated_waste_kwh": 2.0},
    ])
    monkeypatch.setattr(main.llm, "generate_text", lambda task, context: {
        "status": "ok",
        "source": "ollama",
        "content": {
            "summary": "Tòa B002 cao nhất.",
            "findings": [],
            "recommendations": [],
            "limitations": [],
        },
    })

    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/chat",
        json={"question": "Which building has the most waste?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["backend_verified"] is True
    assert "B003" in body["answer"]["summary"]
    assert "B002" not in body["answer"]["summary"]


def test_chat_uses_backend_facts_for_all_topics(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "_cached_occupancy_summary", lambda *args: {
        "occupancy_utilization_pct": 82.4,
        "scheduled_readings": 100,
        "valid_occupancy_readings": 90,
    })
    monkeypatch.setattr(main.alert_queries, "get_all_alerts", lambda **kwargs: [])
    monkeypatch.setattr(main.alert_queries, "get_alert_summary", lambda: {
        "total_alerts": 3, "open_alerts": 2, "acknowledged_alerts": 1, "resolved_alerts": 0,
    })
    monkeypatch.setattr(main, "weekly_report", lambda *args: {
        "energy": {"total_energy_kwh": 100},
        "occupancy": {"occupancy_utilization_pct": 80},
        "waste": {"TOTAL": {"event_count": 4, "estimated_waste_kwh": 5}},
    })
    monkeypatch.setattr(main.llm, "generate_text", lambda task, context: {
        "status": "ok", "source": "ollama", "content": {
            "summary": "Wrong model number 999999",
            "findings": ["Wrong finding"],
            "recommendations": ["Wrong recommendation"],
            "limitations": [],
        },
    })

    cases = [
        ({"question": "What is the occupancy utilization?"}, "82.4"),
        ({"question": "How many open alerts?"}, "2"),
        ({"question": "Give me the weekly report", "week_start": "2026-11-23T00:00:00+07:00"}, "100"),
    ]
    for payload, expected in cases:
        response = TestClient(app, headers=auth_headers("operator")).post("/api/assistant/chat", json=payload)
        assert response.status_code == 200
        body = response.json()
        assert body["backend_verified"] is True
        assert expected in body["answer"]["summary"] or any(expected in item for item in body["answer"]["findings"])
        assert "999999" not in body["answer"]["summary"]
