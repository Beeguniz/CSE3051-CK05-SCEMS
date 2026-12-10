from fastapi.testclient import TestClient

from app import db as db_module
from app.db import get_connection
from app.main import app
from conftest import auth_headers


def _seed_operational_rows(database_path, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", database_path)
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO schedules (room_id, start_time, end_time, expected_students)
            VALUES (?, ?, ?, ?)
            """,
            ("A101", "2026-12-07T10:00:00+07:00", "2026-12-07T10:20:00+07:00", 20),
        )
        readings = [
            ("A101", "2026-12-07T10:00:00+07:00", 4.0, 0.333333, 25.0, 30.0, 50.0, 0, 1, 1, 1, "OK"),
            ("A101", "2026-12-07T10:05:00+07:00", 2.0, 0.166667, 25.5, 30.0, 50.0, 0, 1, 1, 1, "OK"),
        ]
        conn.executemany(
            """
            INSERT INTO sensor_readings (
                room_id, timestamp, power_kw, energy_kwh, temperature_c,
                outdoor_temp_c, humidity_pct, occupancy_count, scheduled,
                ac_on, light_on, sensor_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            readings,
        )
        conn.commit()
    finally:
        conn.close()


def test_health():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_building_list(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/buildings")
    assert response.status_code == 200
    assert response.json()[0]["building_id"] == "B001"


def test_building_not_found(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/buildings/UNKNOWN")
    assert response.status_code == 404


def test_invalid_time_range(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get(
        "/api/energy/summary?start_time=2026-12-08&end_time=2026-12-07"
    )
    assert response.status_code == 422


def test_alerts_list(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/alerts")
    assert response.status_code == 200
    assert response.json() == []


def test_energy_summary_empty_database(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/energy/summary")
    assert response.status_code == 200
    assert response.json()["total_energy_kwh"] == 0
    assert response.json()["total_readings"] == 0


def test_energy_daily_with_filter(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get(
        "/api/energy/daily?building_id=B001&start_time=2026-12-07"
    )
    assert response.status_code == 200
    assert response.json() == []


def test_occupancy_summary_empty_database(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/occupancy/summary?building_id=B001")
    assert response.status_code == 200
    assert response.json()["total_readings"] == 0


def test_waste_summary_empty_database(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/waste/summary?building_id=B001")
    assert response.status_code == 200
    assert response.json()["TOTAL"]["event_count"] == 0


def test_waste_events_reject_unknown_type(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/waste/events?event_type=UNKNOWN")
    assert response.status_code == 422


def test_energy_summary_with_operational_samples(test_database, monkeypatch):
    _seed_operational_rows(test_database, monkeypatch)
    response = TestClient(app).get("/api/energy/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["total_readings"] == 2
    assert body["total_energy_kwh"] == 0.5
    assert body["average_power_kw"] == 3.0


def test_occupancy_summary_with_schedule(test_database, monkeypatch):
    _seed_operational_rows(test_database, monkeypatch)
    response = TestClient(app).get("/api/occupancy/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["scheduled_readings"] == 2
    assert body["valid_occupancy_readings"] == 2
    assert body["occupancy_utilization_pct"] == 0


def test_waste_event_groups_consecutive_samples(test_database, monkeypatch):
    _seed_operational_rows(test_database, monkeypatch)
    response = TestClient(app).get("/api/waste/events?event_type=AC_WASTE")
    assert response.status_code == 200
    events = response.json()
    assert len(events) == 1
    assert events[0]["room_id"] == "A101"
    assert events[0]["duration_minutes"] == 10
    assert events[0]["excess_energy_kwh"] == 0.5


def test_alert_lifecycle_api(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    client = TestClient(app)
    client.headers.update(auth_headers())
    created = client.post(
        "/api/alerts",
        json={
            "room_id": "A101",
            "event_type": "AC_WASTE",
            "start_time": "2026-12-07T10:00:00+07:00",
            "severity": "HIGH",
            "detected_by": "TEST",
            "description": "AC bật khi phòng trống",
        },
    )
    assert created.status_code == 201
    alert_id = created.json()["alert_id"]

    acknowledged = client.patch(
        f"/api/alerts/{alert_id}/status",
        json={"status": "ACKNOWLEDGED"},
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "ACKNOWLEDGED"

    resolved = client.patch(
        f"/api/alerts/{alert_id}/status",
        json={"status": "RESOLVED"},
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"


def test_alert_lifecycle_rejects_skipping_confirmation(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    client = TestClient(app)
    client.headers.update(auth_headers())
    created = client.post(
        "/api/alerts",
        json={
            "room_id": "A101",
            "event_type": "TEST",
            "start_time": "2026-12-07T10:00:00+07:00",
            "severity": "LOW",
            "detected_by": "TEST",
        },
    )
    response = client.patch(
        f"/api/alerts/{created.json()['alert_id']}/status",
        json={"status": "RESOLVED"},
    )
    assert response.status_code == 422


def test_weekly_report_composes_metrics(test_database, monkeypatch):
    _seed_operational_rows(test_database, monkeypatch)
    response = TestClient(app).get(
        "/api/reports/weekly?week_start=2026-12-07T00:00:00%2B07:00&building_id=B001"
    )
    assert response.status_code == 200
    body = response.json()
    assert body["period"]["building_id"] == "B001"
    assert body["energy"]["total_readings"] == 2
    assert body["occupancy"]["scheduled_readings"] == 2
    assert body["is_simulated_data"] is True


def test_weekly_report_rejects_invalid_start(test_database, monkeypatch):
    monkeypatch.setattr(db_module, "DATABASE_PATH", test_database)
    response = TestClient(app).get("/api/reports/weekly?week_start=not-a-date")
    assert response.status_code == 422


def test_cache_key_changes_when_database_changes(test_database, monkeypatch):
    _seed_operational_rows(test_database, monkeypatch)
    client = TestClient(app)
    first = client.get("/api/occupancy/summary")
    assert first.json()["total_readings"] == 2

    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO sensor_readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("A101", "2026-12-07T10:10:00+07:00", 1.0, 0.083333, 26.0, 30.0, 50.0, 0, 1, 1, 1, "OK"),
        )
        conn.commit()
    finally:
        conn.close()

    second = client.get("/api/occupancy/summary")
    assert second.json()["total_readings"] == 3
