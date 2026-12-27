
import pytest

from app.queries.alert_queries import (
    create_alert,
    get_alert_by_id,
    get_all_alerts,
    get_alerts_by_room,
    get_alerts_by_severity,
    update_alert_status,
    update_alert_details,
    get_alert_summary,
    get_alert_counts_by_room,
)


@pytest.fixture
def sample_alert(test_database):
    return create_alert(
        room_id="A101",
        event_type="TEST_EVENT",
        start_time="2026-12-07T10:00:00+07:00",
        end_time="2026-12-07T10:15:00+07:00",
        severity="HIGH",
        detected_by="PYTEST",
        description="Temporary unit test"
    )

def test_create_alert(sample_alert):
    assert sample_alert["status"] == "OPEN"
    assert sample_alert["room_id"] == "A101"


def test_get_alert_by_id(sample_alert):
    result = get_alert_by_id(
        sample_alert["alert_id"]
    )

    assert result is not None


def test_get_alerts_by_room(sample_alert):
    result = get_alerts_by_room("A101")

    assert any(
        x["alert_id"] == sample_alert["alert_id"]
        for x in result
    )


def test_get_alerts_by_severity(sample_alert):
    result = get_alerts_by_severity("HIGH")

    assert any(
        x["alert_id"] == sample_alert["alert_id"]
        for x in result
    )


def test_get_all_alerts(sample_alert):
    result = get_all_alerts(status="OPEN")

    assert any(
        x["alert_id"] == sample_alert["alert_id"]
        for x in result
    )


def test_update_details(sample_alert):
    result = update_alert_details(
        sample_alert["alert_id"],
        severity="CRITICAL",
        description="Updated description"
    )

    assert result["severity"] == "CRITICAL"


def test_valid_status_transitions(sample_alert):
    alert_id = sample_alert["alert_id"]

    first = update_alert_status(
        alert_id,
        "ACKNOWLEDGED"
    )

    assert first["status"] == "ACKNOWLEDGED"

    second = update_alert_status(
        alert_id,
        "RESOLVED"
    )

    assert second["status"] == "RESOLVED"


def test_invalid_status_transition(sample_alert):
    with pytest.raises(ValueError):
        update_alert_status(
            sample_alert["alert_id"],
            "RESOLVED"
        )


def test_alert_summary(sample_alert):
    result = get_alert_summary()

    assert result["total_alerts"] >= 1


def test_room_statistics(sample_alert):
    result = get_alert_counts_by_room()

    assert any(
        x["room_id"] == "A101"
        for x in result
    )


def test_sync_detected_alerts_is_idempotent(test_database):
    from app.queries.alert_queries import sync_detected_alerts

    events = [{
        "room_id": "A101",
        "event_type": "AC_WASTE",
        "start_time": "2026-12-07T10:00:00+07:00",
        "duration_minutes": 15,
        "excess_energy_kwh": 0.75,
    }]

    first = sync_detected_alerts(events)
    second = sync_detected_alerts(events)

    assert first["created_count"] == 1
    assert second["created_count"] == 0
    assert second["skipped_count"] == 1
    assert get_alert_summary()["total_alerts"] == 1


def test_sync_detected_alerts_coalesces_overlapping_waste_events(test_database):
    from app.queries.alert_queries import sync_detected_alerts

    events = [
        {
            "room_id": "A101",
            "event_type": "AC_WASTE",
            "start_time": "2026-12-07T10:00:00+07:00",
            "duration_minutes": 30,
            "excess_energy_kwh": 1.2,
        },
        {
            "room_id": "A101",
            "event_type": "LIGHT_WASTE",
            "start_time": "2026-12-07T10:05:00+07:00",
            "duration_minutes": 20,
            "excess_energy_kwh": 0.2,
        },
    ]

    result = sync_detected_alerts(events)

    assert result["created_count"] == 1
    assert result["coalesced_count"] == 1
    assert get_alert_summary()["total_alerts"] == 1
    alert = get_alert_by_id(result["alert_ids"][0])
    assert "AC_WASTE" in alert["description"]
    assert "LIGHT_WASTE" in alert["description"]
    assert alert["severity"] == "HIGH"


def test_sync_sensor_fault_creates_high_alert_without_waste_claim(test_database):
    from app.queries.alert_queries import sync_detected_alerts

    result = sync_detected_alerts([{
        "room_id": "A101",
        "event_type": "SENSOR_FAULT",
        "sensor_status": "OCCUPANCY_FAULT",
        "start_time": "2026-12-07T10:00:00+07:00",
        "duration_minutes": 10,
        "excess_energy_kwh": 0,
    }])

    alert = get_alert_by_id(result["alert_ids"][0])
    assert result["created_count"] == 1
    assert alert["severity"] == "HIGH"
    assert "occupancy is not trusted" in alert["description"]
