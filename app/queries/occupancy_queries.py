
"""
SCEMS - Occupancy Analysis Queries V1.1

Purpose:
- Analyze actual occupancy against scheduled occupancy.
- Calculate valid occupancy utilization.
- Compare occupancy across buildings and rooms.
- Analyze occupancy by hour.
- Identify potentially underutilized rooms.

Validity rule:
A reading is valid for occupancy utilization only when:
    has_schedule = 1
    AND expected_students > 0

Units:
- occupancy_count: persons
- expected_students: persons
- energy_kwh: kWh

Important:
Underutilization is a screening indicator,
not proof of energy waste.
"""

from typing import Any

from app.db import get_connection


BASE_CTE = """
WITH occupancy_data AS (
    SELECT
        sr.timestamp,
        sr.room_id,
        r.building_id,
        sr.occupancy_count,
        sr.energy_kwh,
        sr.scheduled,

        s.expected_students,

        CASE
            WHEN s.room_id IS NOT NULL THEN 1
            ELSE 0
        END AS has_schedule

    FROM sensor_readings sr

    INNER JOIN rooms r
        ON sr.room_id = r.room_id

    LEFT JOIN schedules s
        ON sr.room_id = s.room_id
        AND sr.timestamp >= s.start_time
        AND sr.timestamp < s.end_time

    WHERE sr.sensor_status = 'OK'
)
"""


VALID_CONDITION = """
has_schedule = 1
AND expected_students > 0
"""


def _build_filters(
    start_time: str | None = None,
    end_time: str | None = None,
    room_id: str | None = None,
    building_id: str | None = None,
) -> tuple[str, list]:

    conditions = []
    params = []

    if start_time is not None:
        conditions.append("timestamp >= ?")
        params.append(start_time)

    if end_time is not None:
        conditions.append("timestamp < ?")
        params.append(end_time)

    if room_id is not None:
        conditions.append("room_id = ?")
        params.append(room_id)

    if building_id is not None:
        conditions.append("building_id = ?")
        params.append(building_id)

    where = (
        "WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    return where, params


def get_occupancy_summary(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> dict[str, Any]:
    """
    Generate overall occupancy KPIs.

    Scheduled readings include all readings inside schedule intervals.
    Valid occupancy readings additionally require expected_students > 0.
    """

    where, params = _build_filters(
        start_time=start_time,
        end_time=end_time,
        building_id=building_id,
    )

    query = BASE_CTE + f"""
        SELECT

            COUNT(*) AS total_readings,

            COALESCE(SUM(has_schedule), 0)
                AS scheduled_readings,

            COALESCE(SUM(
                CASE
                    WHEN has_schedule = 0 THEN 1
                    ELSE 0
                END
            ), 0) AS unscheduled_readings,

            COALESCE(SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN 1 ELSE 0
                END
            ), 0) AS valid_occupancy_readings,

            COALESCE(SUM(
                CASE
                    WHEN has_schedule = 1
                    AND expected_students = 0
                    THEN 1 ELSE 0
                END
            ), 0) AS zero_expected_readings,

            COALESCE(SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    AND occupancy_count > 0
                    THEN 1 ELSE 0
                END
            ), 0) AS occupied_readings,

            COALESCE(SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    AND occupancy_count = 0
                    THEN 1 ELSE 0
                END
            ), 0) AS zero_occupancy_readings,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN occupancy_count
                END
            ) AS average_actual_occupancy,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN expected_students
                END
            ) AS average_expected_occupancy,

            CASE
                WHEN SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN expected_students
                        ELSE 0
                    END
                ) > 0

                THEN
                    100.0 * SUM(
                        CASE
                            WHEN {VALID_CONDITION}
                            THEN occupancy_count
                            ELSE 0
                        END
                    )
                    /
                    SUM(
                        CASE
                            WHEN {VALID_CONDITION}
                            THEN expected_students
                            ELSE 0
                        END
                    )

                ELSE NULL
            END AS occupancy_utilization_pct,

            COALESCE(SUM(
                CASE
                    WHEN has_schedule = 1
                    THEN energy_kwh
                    ELSE 0
                END
            ), 0) AS energy_during_scheduled_kwh,

            COALESCE(SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN energy_kwh
                    ELSE 0
                END
            ), 0) AS energy_during_valid_occupancy_kwh

        FROM occupancy_data

        {where};
    """

    with get_connection() as conn:
        row = conn.execute(query, params).fetchone()

    return dict(row)


def get_room_occupancy(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:

    where, params = _build_filters(
        start_time=start_time,
        end_time=end_time,
        building_id=building_id,
    )

    query = BASE_CTE + f"""
        SELECT
            room_id,
            building_id,

            COUNT(*) AS total_readings,

            SUM(has_schedule) AS scheduled_readings,

            SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN 1 ELSE 0
                END
            ) AS valid_occupancy_readings,

            SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    AND occupancy_count = 0
                    THEN 1 ELSE 0
                END
            ) AS zero_occupancy_scheduled_readings,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN occupancy_count
                END
            ) AS average_actual_occupancy,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN expected_students
                END
            ) AS average_expected_occupancy,

            CASE
                WHEN SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN expected_students
                        ELSE 0
                    END
                ) > 0

                THEN 100.0 * SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN occupancy_count
                        ELSE 0
                    END
                )
                /
                SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN expected_students
                        ELSE 0
                    END
                )

                ELSE NULL
            END AS occupancy_utilization_pct,

            COALESCE(SUM(
                CASE
                    WHEN has_schedule = 1
                    THEN energy_kwh
                    ELSE 0
                END
            ), 0) AS scheduled_energy_kwh

        FROM occupancy_data

        {where}

        GROUP BY room_id, building_id

        ORDER BY
            CASE
                WHEN occupancy_utilization_pct IS NULL
                THEN 1 ELSE 0
            END,
            occupancy_utilization_pct ASC;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_building_occupancy(
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict[str, Any]]:

    where, params = _build_filters(
        start_time=start_time,
        end_time=end_time,
    )

    query = BASE_CTE + f"""
        SELECT
            b.building_id,
            b.building_name,

            COUNT(DISTINCT od.room_id)
                AS monitored_rooms,

            COUNT(*) AS total_readings,

            SUM(od.has_schedule)
                AS scheduled_readings,

            SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN 1 ELSE 0
                END
            ) AS valid_occupancy_readings,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN od.occupancy_count
                END
            ) AS average_actual_occupancy,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN od.expected_students
                END
            ) AS average_expected_occupancy,

            CASE
                WHEN SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN od.expected_students
                        ELSE 0
                    END
                ) > 0

                THEN 100.0 * SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN od.occupancy_count
                        ELSE 0
                    END
                )
                /
                SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN od.expected_students
                        ELSE 0
                    END
                )

                ELSE NULL
            END AS occupancy_utilization_pct,

            COALESCE(SUM(
                CASE
                    WHEN od.has_schedule = 1
                    THEN od.energy_kwh
                    ELSE 0
                END
            ), 0) AS scheduled_energy_kwh

        FROM occupancy_data od

        INNER JOIN buildings b
            ON od.building_id = b.building_id

        {where}

        GROUP BY b.building_id, b.building_name

        ORDER BY
            occupancy_utilization_pct ASC;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_occupancy_by_hour(
    date: str,
    room_id: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Analyze valid occupancy by hour for one date.
    Date format: YYYY-MM-DD.
    """

    where, params = _build_filters(
        start_time=f"{date}T00:00:00",
        end_time=f"{date}T23:59:59.999999",
        room_id=room_id,
        building_id=building_id,
    )

    query = BASE_CTE + f"""
        SELECT
            SUBSTR(timestamp, 12, 2) AS hour,

            COUNT(*) AS valid_occupancy_readings,

            AVG(occupancy_count)
                AS average_actual_occupancy,

            AVG(expected_students)
                AS average_expected_occupancy,

            100.0 * SUM(occupancy_count)
                / NULLIF(SUM(expected_students), 0)
                AS occupancy_utilization_pct,

            SUM(energy_kwh)
                AS energy_during_valid_occupancy_kwh

        FROM occupancy_data

        {where}

        {"AND" if where else "WHERE"}
            {VALID_CONDITION}

        GROUP BY SUBSTR(timestamp, 12, 2)

        ORDER BY hour;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_underutilized_rooms(
    threshold_pct: float = 50.0,
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
    min_scheduled_readings: int = 1,
) -> list[dict[str, Any]]:
    """
    Find rooms with valid occupancy utilization below threshold.

    This is a screening indicator, not proof of energy waste.
    """

    if not 0 <= threshold_pct <= 100:
        raise ValueError(
            "threshold_pct must be between 0 and 100"
        )

    if min_scheduled_readings < 1:
        raise ValueError(
            "min_scheduled_readings must be at least 1"
        )

    where, params = _build_filters(
        start_time=start_time,
        end_time=end_time,
        building_id=building_id,
    )

    params.extend([
        min_scheduled_readings,
        threshold_pct
    ])

    query = BASE_CTE + f"""
        SELECT
            room_id,
            building_id,

            COUNT(*) AS total_readings,

            SUM(has_schedule)
                AS scheduled_readings,

            SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN 1 ELSE 0
                END
            ) AS valid_occupancy_readings,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN occupancy_count
                END
            ) AS average_actual_occupancy,

            AVG(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN expected_students
                END
            ) AS average_expected_occupancy,

            100.0 * SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN occupancy_count
                    ELSE 0
                END
            )
            /
            NULLIF(
                SUM(
                    CASE
                        WHEN {VALID_CONDITION}
                        THEN expected_students
                        ELSE 0
                    END
                ), 0
            ) AS occupancy_utilization_pct,

            SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN energy_kwh
                    ELSE 0
                END
            ) AS energy_during_valid_occupancy_kwh

        FROM occupancy_data

        {where}

        GROUP BY room_id, building_id

        HAVING
            SUM(
                CASE
                    WHEN {VALID_CONDITION}
                    THEN 1 ELSE 0
                END
            ) >= ?

            AND occupancy_utilization_pct < ?

        ORDER BY occupancy_utilization_pct ASC;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":

    print("=" * 65)
    print("SCEMS - OCCUPANCY ANALYSIS V1.1")
    print("=" * 65)

    print("\n1. OCCUPANCY SUMMARY")

    summary = get_occupancy_summary()

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\n2. OCCUPANCY BY BUILDING")

    for item in get_building_occupancy():
        print(
            item["building_name"],
            "Utilization:",
            item["occupancy_utilization_pct"],
            "%"
        )

    print("\n3. ROOM OCCUPANCY - FIRST 5")

    for item in get_room_occupancy()[:5]:
        print(
            item["room_id"],
            "Utilization:",
            item["occupancy_utilization_pct"],
            "%"
        )

    print("\n4. UNDERUTILIZED ROOMS (BELOW 50%)")

    for item in get_underutilized_rooms():
        print(
            item["room_id"],
            "Utilization:",
            f"{item['occupancy_utilization_pct']:.2f}%"
        )

    print("\n" + "=" * 65)
    print("OCCUPANCY QUERY V1.1: SUCCESS")
