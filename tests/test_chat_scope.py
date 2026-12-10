import codecs

from fastapi.testclient import TestClient

from app import llm, main
from app.auth import create_access_token


def _question(value: str) -> str:
    return codecs.decode(value, "unicode_escape")


def _client() -> TestClient:
    return TestClient(
        main.app,
        headers={
            "Authorization": "Bearer "
            + create_access_token({"username": "test-operator", "role": "operator"})
        },
    )


def test_multi_intent_uses_building_near_waste_topic(monkeypatch):
    question = _question(
        r"So s\u00e1nh \u0111i\u1ec7n n\u0103ng T\u00f2a A v\u00e0 T\u00f2a B. T\u00f2a B c\u00f3 b\u1ea5t th\u01b0\u1eddng n\u00e0o?"
    )
    assert main._building_for_topic(question, "waste") == "B002"
    monkeypatch.setattr(main.energy_queries, "get_total_energy", lambda **filters: {
        "total_energy_kwh": 5, "average_power_kw": 1, "peak_power_kw": 2, "total_readings": 10,
    })
    monkeypatch.setattr(main, "_cached_waste_summary", lambda version, start, end, building: {
        "TOTAL": {"event_count": 7 if building == "B002" else 1, "estimated_waste_kwh": 2.0}
    })
    monkeypatch.setattr(llm, "generate_text", lambda task, context: {
        "status": "fallback", "source": "deterministic_template", "content": {}
    })
    response = _client().post("/api/assistant/chat", json={"question": question})
    assert response.status_code == 200
    assert "7" in response.json()["answer"]["summary"]


def test_weekly_summary_uses_backend_template_without_llm(monkeypatch):
    monkeypatch.setattr(main, "weekly_report", lambda week_start, building_id: {
        "energy": {"total_energy_kwh": 4},
        "occupancy": {"occupancy_utilization_pct": 80},
        "waste": {"TOTAL": {"event_count": 2, "estimated_waste_kwh": 1}},
    })
    monkeypatch.setattr(
        llm,
        "generate_text",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("Ollama must not be called")),
    )
    response = _client().post(
        "/api/assistant/weekly-summary",
        json={"week_start": "2026-10-24T00:00:00", "building_id": "B001"},
    )
    assert response.status_code == 200
    assert response.json()["source"] == "deterministic_template"
    assert "4" in response.json()["content"]["summary"]
