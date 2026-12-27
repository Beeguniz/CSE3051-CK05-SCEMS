
"""
SCEMS - Energy Waste Analysis
Version: 1.0
Database: SQLite

Detection rules:
1. AC_WASTE
2. LIGHT_WASTE
3. AFTER_HOURS
4. POWER_SPIKE

Ground Truth is NOT used by detection functions.
Sampling interval: 5 minutes.
"""

from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from threading import RLock

import app.db as db_module
from app.db import get_connection
from app.detection.power_baseline import is_spike, DEFAULT_MULTIPLIER, DEFAULT_MINUTES

INTERVAL_MINUTES = 5
MIN_EVENT_MINUTES = 10
# AFTER_HOURS is an operational indicator and needs a longer persistence
# window than direct AC/LIGHT waste signals to avoid schedule-boundary noise.
MIN_EVENT_MINUTES_BY_TYPE = {
    "AC_WASTE": MIN_EVENT_MINUTES,
    "LIGHT_WASTE": MIN_EVENT_MINUTES,
    "AFTER_HOURS": 40,
    "POWER_SPIKE": DEFAULT_MINUTES,
    "SENSOR_FAULT": MIN_EVENT_MINUTES,
}
# Compatibility name: now a robust deviation multiplier, not installed-power ratio.
POWER_SPIKE_FACTOR = DEFAULT_MULTIPLIER

VALID_EVENT_TYPES = {
    "AC_WASTE",
    "LIGHT_WASTE",
    "AFTER_HOURS",
    "POWER_SPIKE",
    "SENSOR_FAULT",
}
_DETECTION_CACHE_LOCK = RLock()


def _default_min_duration(event_type):
    return MIN_EVENT_MINUTES_BY_TYPE[event_type]


def _database_cache_key():
    """Invalidate detector cache when the active SQLite file changes."""
    try:
        return str(db_module.DATABASE_PATH), db_module.DATABASE_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        return str(db_module.DATABASE_PATH), 0


@lru_cache(maxsize=128)
def _cached_detect_all_events(
    database_path,
    database_version,
    start_time=None,
    end_time=None,
    building_id=None,
):
    """Compute all event types once for a filter/database snapshot."""
    return detect_all_events(
        start_time=start_time,
        end_time=end_time,
        building_id=building_id,
    )


def _get_cached_events(start_time=None, end_time=None, building_id=None):
    path, version = _database_cache_key()
    # Serialize cache misses so concurrent dashboard panels do not run the
    # same full-dataset detector twice at startup.
    with _DETECTION_CACHE_LOCK:
        return _cached_detect_all_events(path, version, start_time, end_time, building_id)


def get_sensor_data(
    start_time=None,
    end_time=None,
    room_id=None,
    building_id=None
):
    """
    Retrieve operational sensor data.

    Ground Truth is deliberately excluded.
    """

    conditions = []
    params = []

    if start_time:
        conditions.append("sr.timestamp >= ?")
        params.append(start_time)

    if end_time:
        conditions.append("sr.timestamp < ?")
        params.append(end_time)

    if room_id:
        conditions.append("sr.room_id = ?")
        params.append(room_id)

    if building_id:
        conditions.append("r.building_id = ?")
        params.append(building_id)

    where = (
        "WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    query = f"""
        SELECT
            sr.timestamp,
            sr.room_id,
            r.building_id,

            sr.power_kw,
            sr.energy_kwh,
            sr.occupancy_count,
            sr.scheduled,
            sr.ac_on,
            sr.light_on,
            sr.sensor_status,

            r.base_kw,
            r.ac_kw,
            r.light_kw,
            r.other_kw,

            (
                r.base_kw +
                r.ac_kw +
                r.light_kw +
                r.other_kw
            ) AS installed_total_kw

        FROM sensor_readings sr

        INNER JOIN rooms r
            ON sr.room_id = r.room_id

        {where}
    """

    with get_connection() as conn:
        return [
            dict(row)
            for row in conn.execute(query, params)
        ]


def _is_valid(row):
    return (
        row["sensor_status"] == "OK"
        and row["power_kw"] is not None
        and row["occupancy_count"] is not None
    )


def _is_after_hours(row):
    """Return true only for unscheduled activity in the defined night window."""
    hour = datetime.fromisoformat(row["timestamp"]).hour
    return (
        row["scheduled"] == 0
        and (hour >= 18 or hour < 6)
    )


def _get_candidates(
    event_type,
    start_time=None,
    end_time=None,
    room_id=None,
    building_id=None,
    power_spike_factor=POWER_SPIKE_FACTOR
):
    """
    Generate event candidates from operational data.
    """

    rows = get_sensor_data(
        start_time=start_time,
        end_time=end_time,
        room_id=room_id,
        building_id=building_id
    )

    candidates = []

    for row in rows:

        if event_type == "SENSOR_FAULT":
            detected = row["sensor_status"] != "OK"
            estimated_kw = 0
            if detected:
                candidates.append({
                    **row,
                    "event_type": event_type,
                    "estimated_waste_kw": estimated_kw,
                })
            continue

        if not _is_valid(row):
            continue

        ac_kw = row["ac_kw"]
        light_kw = row["light_kw"]
        base_kw = row["base_kw"]

        if event_type == "AC_WASTE":

            detected = (
                row["ac_on"] == 1
                and row["occupancy_count"] == 0
            )

            estimated_kw = ac_kw if detected else 0

        elif event_type == "LIGHT_WASTE":

            detected = (
                row["light_on"] == 1
                and row["occupancy_count"] == 0
            )

            estimated_kw = light_kw if detected else 0

        elif event_type == "AFTER_HOURS":

            detected = (
                _is_after_hours(row)
                and row["occupancy_count"] == 0
                and (
                    row["ac_on"] == 1
                    or row["light_on"] == 1
                )
            )

            # Diagnostic event only.
            # Do not automatically classify all power
            # consumption outside schedule as waste.
            estimated_kw = 0

        elif event_type == "POWER_SPIKE":

            detected = is_spike(row, power_spike_factor)

            # Anomaly indicator, not automatically
            # confirmed wasted energy.
            estimated_kw = 0

        else:
            raise ValueError(
                f"Unsupported event type: {event_type}"
            )

        if detected:
            candidates.append({
                **row,
                "event_type": event_type,
                "estimated_waste_kw": estimated_kw,
            })

    return candidates


def group_waste_events(
    candidates,
    min_duration_minutes=MIN_EVENT_MINUTES
):
    """
    Group consecutive five-minute readings
    into independent events.

    Grouping key:
        room_id + event_type

    A gap greater than five minutes starts
    a new event.
    """

    if min_duration_minutes < INTERVAL_MINUTES:
        raise ValueError(
            "Minimum duration must be at least 5 minutes"
        )

    groups = defaultdict(list)

    for row in candidates:
        key = (
            row["room_id"],
            row["event_type"]
        )
        groups[key].append(row)

    events = []

    for (room, event_type), rows in groups.items():

        rows.sort(key=lambda x: x["timestamp"])

        current = []

        def save_event(samples):

            if not samples:
                return

            duration = (
                len(samples) * INTERVAL_MINUTES
            )

            if duration < min_duration_minutes:
                return

            waste_energy = sum(
                sample["estimated_waste_kw"]
                * INTERVAL_MINUTES / 60
                for sample in samples
            )

            events.append({
                "room_id": room,
                "building_id": samples[0]["building_id"],
                "event_type": event_type,
                "start_time": samples[0]["timestamp"],
                "end_time": samples[-1]["timestamp"],
                "duration_minutes": duration,
                "sample_count": len(samples),
                "peak_power_kw": max(
                    x["power_kw"] for x in samples
                ),
                "excess_energy_kwh": round(
                    waste_energy, 6
                ),
                "sensor_status": samples[0].get("sensor_status", "OK"),
            })

        for row in rows:

            if not current:
                current = [row]
                continue

            previous = current[-1]

            from datetime import datetime

            previous_time = datetime.fromisoformat(
                previous["timestamp"]
            )

            current_time = datetime.fromisoformat(
                row["timestamp"]
            )

            gap = (
                current_time - previous_time
            ).total_seconds() / 60

            if gap == INTERVAL_MINUTES:
                current.append(row)
            else:
                save_event(current)
                current = [row]

        save_event(current)

    return sorted(
        events,
        key=lambda x: (
            x["start_time"],
            x["room_id"],
            x["event_type"]
        )
    )


def detect_events(
    event_type,
    start_time=None,
    end_time=None,
    room_id=None,
    building_id=None,
    min_duration_minutes=None,
    power_spike_factor=POWER_SPIKE_FACTOR
):
    if event_type not in VALID_EVENT_TYPES:
        raise ValueError("Invalid event type")

    candidates = _get_candidates(
        event_type,
        start_time=start_time,
        end_time=end_time,
        room_id=room_id,
        building_id=building_id,
        power_spike_factor=power_spike_factor
    )

    return group_waste_events(
        candidates,
        min_duration_minutes if min_duration_minutes is not None
        else _default_min_duration(event_type)
    )


def detect_all_events(
    start_time=None,
    end_time=None,
    room_id=None,
    building_id=None,
    min_duration_minutes=None,
    power_spike_factor=POWER_SPIKE_FACTOR,
):
    """Detect all event types while reading sensor data only once."""
    rows = get_sensor_data(
        start_time=start_time,
        end_time=end_time,
        room_id=room_id,
        building_id=building_id,
    )
    candidates = {event_type: [] for event_type in VALID_EVENT_TYPES}

    for row in rows:
        if row["sensor_status"] != "OK":
            candidates["SENSOR_FAULT"].append({
                **row,
                "event_type": "SENSOR_FAULT",
                "estimated_waste_kw": 0,
            })
            continue

        checks = {
            "AC_WASTE": row["ac_on"] == 1 and row["occupancy_count"] == 0,
            "LIGHT_WASTE": row["light_on"] == 1 and row["occupancy_count"] == 0,
            "AFTER_HOURS": _is_after_hours(row) and row["occupancy_count"] == 0 and (row["ac_on"] == 1 or row["light_on"] == 1),
            "POWER_SPIKE": is_spike(row, power_spike_factor),
        }
        estimated = {
            "AC_WASTE": row["ac_kw"] if checks["AC_WASTE"] else 0,
            "LIGHT_WASTE": row["light_kw"] if checks["LIGHT_WASTE"] else 0,
            "AFTER_HOURS": 0,
            "POWER_SPIKE": 0,
            "SENSOR_FAULT": 0,
        }
        for event_type, detected in checks.items():
            if detected:
                candidates[event_type].append({
                    **row,
                    "event_type": event_type,
                    "estimated_waste_kw": estimated[event_type],
                })

    return {
        event_type: group_waste_events(
            rows,
            min_duration_minutes if min_duration_minutes is not None
            else _default_min_duration(event_type),
        )
        for event_type, rows in candidates.items()
    }


def detect_ac_waste(**kwargs):
    return detect_events("AC_WASTE", **kwargs)


def detect_light_waste(**kwargs):
    return detect_events("LIGHT_WASTE", **kwargs)


def detect_after_hours(**kwargs):
    return detect_events("AFTER_HOURS", **kwargs)


def detect_power_spikes(**kwargs):
    return detect_events("POWER_SPIKE", **kwargs)


def calculate_excess_energy(events):
    """
    Sum estimated AC and lighting waste.

    AFTER_HOURS and POWER_SPIKE are excluded
    to prevent double counting.
    """

    eligible_types = {
        "AC_WASTE",
        "LIGHT_WASTE",
    }

    return round(
        sum(
            event["excess_energy_kwh"]
            for event in events
            if event["event_type"] in eligible_types
        ),
        6
    )


def get_waste_summary(
    start_time=None,
    end_time=None,
    building_id=None
):
    """
    Return detection statistics by event type.
    """

    detected = _get_cached_events(
        start_time=start_time,
        end_time=end_time,
        building_id=building_id,
    )
    all_events = [event for events in detected.values() for event in events]

    summary = {}

    for event_type in sorted(VALID_EVENT_TYPES):

        selected = detected[event_type]

        summary[event_type] = {
            "event_count": len(selected),
            "total_duration_minutes": sum(
                x["duration_minutes"]
                for x in selected
            ),
            "excess_energy_kwh": calculate_excess_energy(
                selected
            ),
        }

    summary["TOTAL"] = {
        "event_count": len(all_events),
        "estimated_waste_kwh": calculate_excess_energy(
            all_events
        ),
    }

    return summary


def get_waste_by_room(
    start_time=None,
    end_time=None,
    building_id=None
):
    """
    Aggregate estimated waste by room.
    """

    detected = _get_cached_events(
        start_time=start_time,
        end_time=end_time,
        building_id=building_id,
    )
    events = [
        event
        for event_type in ("AC_WASTE", "LIGHT_WASTE")
        for event in detected[event_type]
    ]

    result = defaultdict(lambda: {
        "building_id": None,
        "event_count": 0,
        "ac_events": 0,
        "light_events": 0,
        "estimated_waste_kwh": 0.0,
    })

    for event in events:

        item = result[event["room_id"]]

        item["building_id"] = event["building_id"]
        item["event_count"] += 1

        if event["event_type"] == "AC_WASTE":
            item["ac_events"] += 1
        else:
            item["light_events"] += 1

        item["estimated_waste_kwh"] += (
            event["excess_energy_kwh"]
        )

    output = []

    for room_id, item in result.items():

        item["room_id"] = room_id

        item["estimated_waste_kwh"] = round(
            item["estimated_waste_kwh"], 6
        )

        output.append(item)

    return sorted(
        output,
        key=lambda x: x["estimated_waste_kwh"],
        reverse=True
    )


def get_waste_by_building(
    start_time=None,
    end_time=None
):
    rooms = get_waste_by_room(
        start_time=start_time,
        end_time=end_time
    )

    result = defaultdict(lambda: {
        "room_count": 0,
        "event_count": 0,
        "estimated_waste_kwh": 0.0,
    })

    for room in rooms:

        building = result[room["building_id"]]

        building["room_count"] += 1
        building["event_count"] += room["event_count"]

        building["estimated_waste_kwh"] += (
            room["estimated_waste_kwh"]
        )

    return [
        {
            "building_id": key,
            **{
                **value,
                "estimated_waste_kwh": round(
                    value["estimated_waste_kwh"], 6
                )
            }
        }
        for key, value in result.items()
    ]


if __name__ == "__main__":

    print("=" * 65)
    print("SCEMS - ENERGY WASTE ANALYSIS V1.0")
    print("=" * 65)

    for event_type in sorted(VALID_EVENT_TYPES):

        events = detect_events(event_type)

        print(f"\n{event_type}")
        print("Events:", len(events))
        print(
            "Duration:",
            sum(x["duration_minutes"] for x in events),
            "minutes"
        )

    print("\nWASTE SUMMARY")

    for key, value in get_waste_summary().items():
        print(key, value)

    print("\nTOP 10 ROOMS")

    for room in get_waste_by_room()[:10]:
        print(room)

    print("\n" + "=" * 65)
    print("WASTE QUERY: SUCCESS")
