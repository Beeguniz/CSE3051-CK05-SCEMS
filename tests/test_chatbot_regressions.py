import codecs

from fastapi.testclient import TestClient

from app import llm, main
from app.auth import create_access_token
from app.main import app, _room_from_question


def _question(value: str) -> str:
    return codecs.decode(value, "unicode_escape")


def _client() -> TestClient:
    return TestClient(
        app,
        headers={
            "Authorization": "Bearer "
            + create_access_token({"username": "test-operator", "role": "operator"})
        },
    )


def test_building_code_is_not_misclassified_as_room():
    assert _room_from_question("Tòa B001 đang tiêu thụ năng lượng?") is None


def test_chat_building_code_keeps_building_energy_scope(monkeypatch):
    monkeypatch.setattr(main.energy_queries, "get_total_energy", lambda **filters: {
        "total_energy_kwh": 12.0,
        "average_power_kw": 1.0,
        "peak_power_kw": 2.0,
        "total_readings": 12,
    })
    monkeypatch.setattr(llm, "generate_text", lambda task, context: {
        "status": "fallback", "source": "deterministic_template", "content": {}
    })
    response = _client().post(
        "/api/assistant/chat",
        json={"question": _question(r"T\u00f2a B001 \u0111ang ti\u00eau th\u1ee5 n\u0103ng l\u01b0\u1ee3ng nh\u01b0 th\u1ebf n\u00e0o?")},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["scope"]["building_id"] == "B001"
    assert body["scope"]["room_id"] is None
    assert body["scope"]["sample_count"] == 12


def test_chat_rejects_destructive_request(monkeypatch):
    monkeypatch.setattr(llm, "generate_text", lambda task, context: {
        "status": "fallback", "source": "deterministic_template", "content": {}
    })
    response = _client().post(
        "/api/assistant/chat",
        json={"question": _question(r"X\u00f3a to\u00e0n b\u1ed9 c\u1ea3nh b\u00e1o trong database.")},
    )
    assert response.status_code == 422


def test_chat_recognizes_room_check_question(monkeypatch):
    monkeypatch.setattr(main, "_cached_waste_summary", lambda *args: {
        "TOTAL": {"event_count": 2, "estimated_waste_kwh": 1.0}
    })
    monkeypatch.setattr(main, "get_waste_by_building", lambda *args: [
        {"building_id": "B001", "event_count": 2, "estimated_waste_kwh": 1.0}
    ])
    monkeypatch.setattr(llm, "generate_text", lambda task, context: {
        "status": "fallback", "source": "deterministic_template", "content": {}
    })
    response = _client().post(
        "/api/assistant/chat",
        json={"question": _question(r"Ph\u00f2ng n\u00e0o c\u1ea7n \u0111\u01b0\u1ee3c ki\u1ec3m tra tr\u01b0\u1edbc?")},
    )
    assert response.status_code == 200
    assert response.json()["topic"] == "waste"


def test_natural_language_energy_consumption_question_is_in_scope():
    assert main._chat_topics("Tòa nhà B đang tiêu thụ bao nhiêu") == ["energy"]
    assert main._building_from_question("Tòa nhà B đang tiêu thụ bao nhiêu") == "B002"
