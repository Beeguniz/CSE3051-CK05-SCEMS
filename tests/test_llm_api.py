from fastapi.testclient import TestClient
from conftest import auth_headers


def test_chat_extracts_building_entity():
    from app.main import _building_from_question, _chat_intent, _chat_topics, _date_filters_from_question, _room_from_question

    assert _building_from_question("Tòa A dùng bao nhiêu điện?") == "B001"
    assert _building_from_question("building B002 có cảnh báo không?") == "B002"
    assert _room_from_question("phòng A101 dùng bao nhiêu điện") == "A101"
    assert _chat_intent("so sánh điện năng Tòa A và Tòa B") == "compare"
    assert _chat_intent("tòa nào tiêu thụ nhiều điện nhất") == "rank"
    assert _chat_topics("Còn Tòa B thì sao?", ["energy"]) == ["energy"]
    assert _date_filters_from_question("từ 2026-11-01 đến 2026-11-08") == {
        "start_time": "2026-11-01T00:00:00",
        "end_time": "2026-11-09T00:00:00",
    }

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


def test_chat_combines_energy_and_waste_intents(monkeypatch):
    from app import main

    monkeypatch.setattr(main.energy_queries, "get_energy_summary", lambda **filters: {
        "total_energy_kwh": 10,
        "average_power_kw": 1,
        "peak_power_kw": 2,
        "total_readings": 20,
    })
    monkeypatch.setattr(main, "_cached_waste_summary", lambda *args: {
        "TOTAL": {"event_count": 3, "estimated_waste_kwh": 4}
    })
    monkeypatch.setattr(main, "get_waste_by_building", lambda *args: [
        {"building_id": "B002", "event_count": 3, "estimated_waste_kwh": 4}
    ])
    monkeypatch.setattr(main.llm, "generate_text", lambda task, context: {
        "status": "fallback", "source": "deterministic_template", "content": {}
    })

    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/chat",
        json={"question": "How much energy is used and are there any waste anomalies?"},
    )
    assert response.status_code == 200
    assert set(response.json()["topics"]) >= {"energy", "waste"}
    assert "B002" in response.json()["answer"]["summary"]


def test_chat_filters_waste_by_room(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "detect_events", lambda event_type, **kwargs: ([{"event_type": event_type}] if event_type == "AC_WASTE" else []))
    monkeypatch.setattr(main.llm, "generate_text", lambda task, context: {
        "status": "fallback", "source": "deterministic_template", "content": {}
    })
    response = TestClient(app, headers=auth_headers("operator")).post(
        "/api/assistant/chat", json={"question": "Phòng A101 có bất thường gì không?"}
    )
    assert response.status_code == 200
    assert response.json()["scope"]["room_id"] == "A101"
    assert "1 sự kiện" in response.json()["answer"]["summary"]


# ---------- GET /api/assistant/status ----------

import json
from urllib.error import URLError


class _FakeResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _status(monkeypatch, fake_urlopen, model="qwen2.5:3b", timeout="8"):
    from app import main

    monkeypatch.setenv("SCEMS_LLM_MODEL", model)
    monkeypatch.setenv("SCEMS_LLM_TIMEOUT_SECONDS", timeout)
    monkeypatch.setattr(main, "urlopen", fake_urlopen)
    return TestClient(app, headers=auth_headers("operator")).get("/api/assistant/status")


def test_status_ready_when_ollama_running_and_model_installed(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request.full_url, timeout))
        return _FakeResponse({"models": [{"name": "qwen2.5:3b"}, {"name": "llama3:latest"}]})

    response = _status(monkeypatch, fake_urlopen, timeout="12")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["ollama_running"] is True
    assert body["model"] == "qwen2.5:3b"
    assert body["model_available"] is True
    assert body["timeout_seconds"] == 12.0
    assert body["reason"] is None
    assert calls[0][0].endswith("/api/tags")
    assert calls[0][1] <= 2.0  # probe is capped, not the full generation timeout


def test_status_fallback_when_ollama_is_off(monkeypatch):
    def fake_urlopen(request, timeout):
        raise URLError("connection refused")

    response = _status(monkeypatch, fake_urlopen)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "fallback"
    assert body["ollama_running"] is False
    assert body["model_available"] is False
    assert body["timeout_seconds"] == 8.0
    assert "not reachable" in body["reason"]


def test_status_fallback_when_model_not_installed(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"models": [{"name": "llama3:latest"}]})

    response = _status(monkeypatch, fake_urlopen, model="khong-ton-tai:1b")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "fallback"
    assert body["ollama_running"] is True
    assert body["model"] == "khong-ton-tai:1b"
    assert body["model_available"] is False
    assert "khong-ton-tai:1b" in body["reason"]


def test_status_matches_model_without_tag_as_latest(monkeypatch):
    def fake_urlopen(request, timeout):
        return _FakeResponse({"models": [{"name": "llama3:latest"}]})

    assert _status(monkeypatch, fake_urlopen, model="llama3").json()["status"] == "ready"


def test_status_requires_operator_or_admin():
    response = TestClient(app, headers=auth_headers("viewer")).get("/api/assistant/status")
    assert response.status_code == 403
