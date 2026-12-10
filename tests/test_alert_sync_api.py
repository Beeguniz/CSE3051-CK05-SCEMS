from fastapi.testclient import TestClient

from app import db as db_module, main
from app.auth import create_access_token


def test_sync_detected_alerts_endpoint_is_operator_only(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    monkeypatch.setattr(main.waste_queries, "_get_cached_events", lambda **kwargs: {
        "AC_WASTE": [{
            "room_id": "A101",
            "event_type": "AC_WASTE",
            "start_time": "2026-12-07T10:00:00+07:00",
            "duration_minutes": 10,
            "excess_energy_kwh": 0.5,
        }],
        "LIGHT_WASTE": [],
        "AFTER_HOURS": [],
        "POWER_SPIKE": [],
    })
    token = create_access_token({"username": "operator", "role": "operator"})
    client = TestClient(app=main.app, headers={"Authorization": f"Bearer {token}"})

    first = client.post("/api/alerts/sync-detected", json={})
    second = client.post("/api/alerts/sync-detected", json={})

    assert first.status_code == 200
    assert first.json()["created_count"] == 1
    assert second.json()["created_count"] == 0
    assert second.json()["skipped_count"] == 1

    viewer = TestClient(main.app)
    assert viewer.post("/api/alerts/sync-detected", json={}).status_code == 401
