
"""
SCEMS - Alert Management Queries
Version: 1.0

Responsibilities:
- Create operational alerts
- Retrieve and filter alerts
- Update alert information
- Manage alert lifecycle
- Generate alert statistics
"""

from datetime import datetime, timedelta

from app.db import get_connection


# =========================================================
# CONFIGURATION
# =========================================================

VALID_SEVERITIES = {
    "LOW",
    "MEDIUM",
    "HIGH",
    "CRITICAL"
}

VALID_STATUSES = {
    "OPEN",
    "ACKNOWLEDGED",
    "RESOLVED"
}

ALLOWED_TRANSITIONS = {
    "OPEN": {"ACKNOWLEDGED"},
    "ACKNOWLEDGED": {"RESOLVED"},
    "RESOLVED": set()
}

DETECTION_SEVERITIES = {
    "AC_WASTE": "HIGH",
    "LIGHT_WASTE": "MEDIUM",
    "AFTER_HOURS": "MEDIUM",
    "POWER_SPIKE": "CRITICAL",
    "SENSOR_FAULT": "HIGH",
}

OPERATIONAL_OVERLAP_TYPES = {"AC_WASTE", "LIGHT_WASTE", "AFTER_HOURS"}
SEVERITY_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


# =========================================================
# VALIDATION
# =========================================================

def validate_required_text(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{field_name} must be a non-empty string"
        )

    return value.strip()


def validate_severity(severity):
    severity = validate_required_text(
        severity, "severity"
    ).upper()

    if severity not in VALID_SEVERITIES:
        raise ValueError(
            f"Invalid severity: {severity}"
        )

    return severity


def validate_datetime(value, field_name):
    value = validate_required_text(
        value, field_name
    )

    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError(
            f"Invalid {field_name}: {value}"
        ) from error

    return parsed


def validate_time_range(start_time, end_time):
    start = validate_datetime(
        start_time, "start_time"
    )

    if end_time is not None:
        end = validate_datetime(
            end_time, "end_time"
        )

        if start.tzinfo != end.tzinfo:
            raise ValueError(
                "start_time and end_time "
                "must use the same timezone convention"
            )

        if end <= start:
            raise ValueError(
                "end_time must be later than start_time"
            )


def validate_limit(limit):
    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit <= 0
    ):
        raise ValueError(
            "limit must be a positive integer"
        )


# =========================================================
# CREATE
# =========================================================

def create_alert(
    room_id,
    event_type,
    start_time,
    severity,
    detected_by,
    end_time=None,
    description=None
):
    """
    Create a new operational alert.

    Initial status: OPEN.
    """

    room_id = validate_required_text(
        room_id, "room_id"
    )

    event_type = validate_required_text(
        event_type, "event_type"
    )

    detected_by = validate_required_text(
        detected_by, "detected_by"
    )

    severity = validate_severity(severity)

    validate_time_range(
        start_time, end_time
    )

    if description is not None:
        if not isinstance(description, str):
            raise ValueError(
                "description must be a string or None"
            )

        description = description.strip() or None

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO alerts (
                room_id,
                event_type,
                start_time,
                end_time,
                severity,
                description,
                status,
                detected_by
            )
            VALUES (?, ?, ?, ?, ?, ?, 'OPEN', ?)
            """,
            (
                room_id,
                event_type,
                start_time,
                end_time,
                severity,
                description,
                detected_by
            )
        )

        alert_id = cursor.lastrowid

        conn.commit()

        return get_alert_by_id(alert_id)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def sync_detected_alerts(events, detected_by="RULE_BASED"):
    """Materialize detector events as idempotent operational alerts.

    Detection remains read-only; this explicit command creates only missing
    alerts identified by (room, event type, start time). Existing alerts keep
    their lifecycle status and are never reopened or overwritten.
    """
    if not isinstance(events, list):
        raise ValueError("events must be a list")
    detected_by = validate_required_text(detected_by, "detected_by")
    created = []
    skipped = 0
    coalesced_events = _coalesce_operational_events(events)
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for event in coalesced_events:
            event_type = validate_required_text(event.get("event_type"), "event_type")
            room_id = validate_required_text(event.get("room_id"), "room_id")
            start_time = validate_required_text(event.get("start_time"), "start_time")
            validate_datetime(start_time, "start_time")
            duration = max(1, int(event.get("duration_minutes") or 1))
            end_time = (datetime.fromisoformat(start_time) + timedelta(minutes=duration)).isoformat()
            existing_types = (
                OPERATIONAL_OVERLAP_TYPES
                if event_type in OPERATIONAL_OVERLAP_TYPES
                else {event_type}
            )
            placeholders = ", ".join("?" for _ in existing_types)
            existing = conn.execute(
                f"""
                SELECT alert_id FROM alerts
                WHERE room_id = ?
                  AND event_type IN ({placeholders})
                  AND start_time < ?
                  AND COALESCE(end_time, start_time) > ?
                """,
                (room_id, *sorted(existing_types), end_time, start_time),
            ).fetchone()
            if existing is not None:
                skipped += 1
                continue
            severity = DETECTION_SEVERITIES.get(event_type, "MEDIUM")
            event_types = event.get("event_types", [event_type])
            if event_types:
                severity = max(
                    (DETECTION_SEVERITIES.get(item, "MEDIUM") for item in event_types),
                    key=lambda item: SEVERITY_RANK[item],
                )
            if "SENSOR_FAULT" in event_types:
                description = (
                    f"Sensor fault detected ({event.get('sensor_status', 'NON_OK')}); "
                    f"occupancy is not trusted, so AC/LIGHT waste was not inferred; "
                    f"duration={duration} minutes."
                )
            else:
                description = (
                    f"Detected {', '.join(event_types)}; duration={duration} minutes; "
                    f"estimated_waste_kwh={event.get('excess_energy_kwh', 0)}."
                )
            cursor = conn.execute(
                """
                INSERT INTO alerts (
                    room_id, event_type, start_time, end_time, severity,
                    description, status, detected_by
                ) VALUES (?, ?, ?, ?, ?, ?, 'OPEN', ?)
                """,
                (room_id, event_type, start_time, end_time, severity, description, detected_by),
            )
            created.append(cursor.lastrowid)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return {
        "created_count": len(created),
        "skipped_count": skipped,
        "coalesced_count": len(events) - len(coalesced_events),
        "alert_ids": created,
    }


def _coalesce_operational_events(events):
    """Merge overlapping waste detections into one operational alert."""
    clusters = []
    for event in sorted(
        events,
        key=lambda item: (item.get("room_id", ""), item.get("start_time", ""), item.get("event_type", "")),
    ):
        event_type = validate_required_text(event.get("event_type"), "event_type")
        if (
            clusters
            and event.get("room_id") == clusters[-1].get("room_id")
            and event_type in OPERATIONAL_OVERLAP_TYPES
            and clusters[-1]["event_types"] & OPERATIONAL_OVERLAP_TYPES
            and datetime.fromisoformat(event["start_time"]) < datetime.fromisoformat(clusters[-1]["end_time"])
        ):
            clusters[-1]["end_time"] = max(
                datetime.fromisoformat(clusters[-1]["end_time"]),
                datetime.fromisoformat(event["start_time"])
                + timedelta(minutes=max(1, int(event.get("duration_minutes") or 1))),
            ).isoformat()
            clusters[-1]["duration_minutes"] = max(
                clusters[-1]["duration_minutes"],
                int(event.get("duration_minutes") or 1),
            )
            clusters[-1]["event_types"].add(event_type)
            clusters[-1]["excess_energy_kwh"] += float(event.get("excess_energy_kwh") or 0)
            continue
        duration = max(1, int(event.get("duration_minutes") or 1))
        end_time = (
            datetime.fromisoformat(event["start_time"]) + timedelta(minutes=duration)
        ).isoformat()
        clusters.append({
            **event,
            "event_type": event_type,
            "event_types": {event_type},
            "end_time": end_time,
            "duration_minutes": duration,
            "excess_energy_kwh": float(event.get("excess_energy_kwh") or 0),
        })
    for cluster in clusters:
        cluster["event_types"] = sorted(cluster["event_types"])
    return clusters


# =========================================================
# READ
# =========================================================

def get_alert_by_id(alert_id):
    if (
        not isinstance(alert_id, int)
        or isinstance(alert_id, bool)
        or alert_id <= 0
    ):
        raise ValueError(
            "alert_id must be a positive integer"
        )

    conn = get_connection()

    try:
        row = conn.execute(
            """
            SELECT *
            FROM alerts
            WHERE alert_id = ?
            """,
            (alert_id,)
        ).fetchone()

        return dict(row) if row else None

    finally:
        conn.close()


def get_all_alerts(
    status=None,
    severity=None,
    limit=100,
    offset=0
):
    validate_limit(limit)

    if (
        not isinstance(offset, int)
        or isinstance(offset, bool)
        or offset < 0
    ):
        raise ValueError(
            "offset must be a non-negative integer"
        )

    conditions = []
    params = []

    if status is not None:
        status = validate_required_text(
            status, "status"
        ).upper()

        if status not in VALID_STATUSES:
            raise ValueError("Invalid status")

        conditions.append("status = ?")
        params.append(status)

    if severity is not None:
        severity = validate_severity(severity)

        conditions.append("severity = ?")
        params.append(severity)

    where_clause = ""

    if conditions:
        where_clause = (
            "WHERE " + " AND ".join(conditions)
        )

    query = f"""
        SELECT *
        FROM alerts
        {where_clause}
        ORDER BY created_at DESC, alert_id DESC
        LIMIT ? OFFSET ?
    """

    params.extend([limit, offset])

    conn = get_connection()

    try:
        rows = conn.execute(
            query, params
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_alerts_by_room(room_id):
    room_id = validate_required_text(
        room_id, "room_id"
    )

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT *
            FROM alerts
            WHERE room_id = ?
            ORDER BY start_time DESC, alert_id DESC
            """,
            (room_id,)
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_alerts_by_severity(severity):
    severity = validate_severity(severity)

    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT *
            FROM alerts
            WHERE severity = ?
            ORDER BY created_at DESC, alert_id DESC
            """,
            (severity,)
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


# =========================================================
# UPDATE STATUS
# =========================================================

def update_alert_status(alert_id, new_status):
    """
    Valid transitions:
        OPEN -> ACKNOWLEDGED
        ACKNOWLEDGED -> RESOLVED
    """

    if (
        not isinstance(alert_id, int)
        or isinstance(alert_id, bool)
        or alert_id <= 0
    ):
        raise ValueError(
            "alert_id must be a positive integer"
        )

    new_status = validate_required_text(
        new_status, "new_status"
    ).upper()

    if new_status not in VALID_STATUSES:
        raise ValueError(
            f"Invalid status: {new_status}"
        )

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute(
            """
            SELECT status
            FROM alerts
            WHERE alert_id = ?
            """,
            (alert_id,)
        ).fetchone()

        if row is None:
            raise ValueError(
                f"Alert {alert_id} does not exist"
            )

        current_status = row["status"]

        allowed = ALLOWED_TRANSITIONS[
            current_status
        ]

        if new_status not in allowed:
            raise ValueError(
                f"Invalid transition: "
                f"{current_status} -> {new_status}"
            )

        conn.execute(
            """
            UPDATE alerts
            SET status = ?
            WHERE alert_id = ?
            """,
            (new_status, alert_id)
        )

        conn.commit()

        return get_alert_by_id(alert_id)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =========================================================
# UPDATE DETAILS
# =========================================================

def update_alert_details(
    alert_id,
    severity=None,
    description=None,
    end_time=None
):
    if (
        not isinstance(alert_id, int)
        or isinstance(alert_id, bool)
        or alert_id <= 0
    ):
        raise ValueError(
            "alert_id must be a positive integer"
        )

    if severity is None and (
        description is None and end_time is None
    ):
        raise ValueError(
            "At least one field must be provided"
        )

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        current = conn.execute(
            """
            SELECT *
            FROM alerts
            WHERE alert_id = ?
            """,
            (alert_id,)
        ).fetchone()

        if current is None:
            raise ValueError(
                f"Alert {alert_id} does not exist"
            )

        updates = []
        params = []

        if severity is not None:
            severity = validate_severity(severity)

            updates.append("severity = ?")
            params.append(severity)

        if description is not None:
            if not isinstance(description, str):
                raise ValueError(
                    "description must be a string"
                )

            updates.append("description = ?")
            params.append(
                description.strip() or None
            )

        if end_time is not None:
            start = validate_datetime(
                current["start_time"], "start_time"
            )

            end = validate_datetime(
                end_time, "end_time"
            )

            if start.tzinfo != end.tzinfo:
                raise ValueError(
                    "Timezone conventions must match"
                )

            if end <= start:
                raise ValueError(
                    "end_time must be later than start_time"
                )

            updates.append("end_time = ?")
            params.append(end_time)

        params.append(alert_id)

        query = f"""
            UPDATE alerts
            SET {", ".join(updates)}
            WHERE alert_id = ?
        """

        conn.execute(query, params)

        conn.commit()

        return get_alert_by_id(alert_id)

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =========================================================
# STATISTICS
# =========================================================

def get_alert_summary():
    conn = get_connection()

    try:
        total = conn.execute(
            """
            SELECT
                COUNT(*) AS total_alerts,

                SUM(CASE
                    WHEN status = 'OPEN'
                    THEN 1 ELSE 0
                END) AS open_alerts,

                SUM(CASE
                    WHEN status = 'ACKNOWLEDGED'
                    THEN 1 ELSE 0
                END) AS acknowledged_alerts,

                SUM(CASE
                    WHEN status = 'RESOLVED'
                    THEN 1 ELSE 0
                END) AS resolved_alerts,

                SUM(CASE
                    WHEN severity = 'LOW'
                    THEN 1 ELSE 0
                END) AS low_alerts,

                SUM(CASE
                    WHEN severity = 'MEDIUM'
                    THEN 1 ELSE 0
                END) AS medium_alerts,

                SUM(CASE
                    WHEN severity = 'HIGH'
                    THEN 1 ELSE 0
                END) AS high_alerts,

                SUM(CASE
                    WHEN severity = 'CRITICAL'
                    THEN 1 ELSE 0
                END) AS critical_alerts

            FROM alerts
            """
        ).fetchone()

        return {
            key: value if value is not None else 0
            for key, value in dict(total).items()
        }

    finally:
        conn.close()


def get_alert_counts_by_room():
    conn = get_connection()

    try:
        rows = conn.execute(
            """
            SELECT
                a.room_id,
                b.building_id,
                b.building_name,

                COUNT(*) AS total_alerts,

                SUM(CASE
                    WHEN a.status = 'OPEN'
                    THEN 1 ELSE 0
                END) AS open_alerts,

                SUM(CASE
                    WHEN a.severity = 'CRITICAL'
                    THEN 1 ELSE 0
                END) AS critical_alerts

            FROM alerts a

            JOIN rooms r
                ON a.room_id = r.room_id

            JOIN buildings b
                ON r.building_id = b.building_id

            GROUP BY
                a.room_id,
                b.building_id,
                b.building_name

            ORDER BY total_alerts DESC, a.room_id
            """
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


# =========================================================
# MODULE EXECUTION
# =========================================================

if __name__ == "__main__":

    print("=" * 65)
    print("SCEMS - ALERT MANAGEMENT")
    print("=" * 65)

    print("\nALERT SUMMARY")

    summary = get_alert_summary()

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\nLATEST ALERTS")

    alerts = get_all_alerts(limit=10)

    for alert in alerts:
        print(alert)

    print("\nALERT MODULE: SUCCESS")
