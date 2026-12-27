
"""
SCEMS - Energy Consumption Queries
Module: app/queries/energy_queries.py

Responsibilities:
- Calculate total energy consumption.
- Analyze daily and hourly energy consumption.
- Analyze energy consumption by room and building.
- Generate energy KPIs for the dashboard.

Unit:
- power_kw: kW
- energy_kwh: kWh

Important:
Energy consumption is calculated using SUM(energy_kwh),
not SUM(power_kw).
"""

from typing import Any

from app.db import get_connection


def _build_filters(
    start_time: str | None = None,
    end_time: str | None = None,
    room_id: str | None = None,
    building_id: str | None = None,
) -> tuple[str, list]:
    """
    Build parameterized SQL filters.

    start_time: inclusive
    end_time: exclusive
    """

    conditions = []
    params = []

    # Faulty readings must not contaminate energy KPIs.
    conditions.append("sr.sensor_status = 'OK'")

    if start_time is not None:
        conditions.append("sr.timestamp >= ?")
        params.append(start_time)

    if end_time is not None:
        conditions.append("sr.timestamp < ?")
        params.append(end_time)

    if room_id is not None:
        conditions.append("sr.room_id = ?")
        params.append(room_id)

    if building_id is not None:
        conditions.append("""
            EXISTS (
                SELECT 1
                FROM rooms r
                WHERE r.room_id = sr.room_id
                  AND r.building_id = ?
            )
        """)
        params.append(building_id)

    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    return where_clause, params


def get_total_energy(
    start_time: str | None = None,
    end_time: str | None = None,
    room_id: str | None = None,
    building_id: str | None = None,
) -> dict[str, Any]:
    """
    Calculate total energy consumption.

    Returns:
    - total_energy_kwh
    - average_power_kw
    - peak_power_kw
    - total_readings
    """

    where, params = _build_filters(
        start_time, end_time, room_id, building_id
    )

    query = f"""
        SELECT
            COALESCE(SUM(sr.energy_kwh), 0)
                AS total_energy_kwh,

            COALESCE(AVG(sr.power_kw), 0)
                AS average_power_kw,

            COALESCE(MAX(sr.power_kw), 0)
                AS peak_power_kw,

            COUNT(*) AS total_readings

        FROM sensor_readings sr

        {where};
    """

    with get_connection() as conn:
        row = conn.execute(query, params).fetchone()

    return dict(row)


def get_daily_energy(
    start_time: str | None = None,
    end_time: str | None = None,
    room_id: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Calculate energy consumption grouped by day.
    """

    where, params = _build_filters(
        start_time, end_time, room_id, building_id
    )

    query = f"""
        SELECT sr.timestamp, sr.energy_kwh, sr.power_kw
        FROM sensor_readings sr
        {where}
    """

    # Aggregate in Python to avoid SQLite temporary GROUP BY files on machines
    # whose system drive is nearly full. The API layer caches this result.
    daily: dict[str, dict[str, float | int]] = {}
    with get_connection() as conn:
        for row in conn.execute(query, params):
            date = row["timestamp"][:10]
            item = daily.setdefault(date, {
                "date": date,
                "total_energy_kwh": 0.0,
                "power_sum": 0.0,
                "peak_power_kw": 0.0,
                "total_readings": 0,
            })
            item["total_energy_kwh"] += row["energy_kwh"]
            item["power_sum"] += row["power_kw"]
            item["peak_power_kw"] = max(item["peak_power_kw"], row["power_kw"])
            item["total_readings"] += 1

    return [
        {
            "date": date,
            "total_energy_kwh": item["total_energy_kwh"],
            "average_power_kw": item["power_sum"] / item["total_readings"],
            "peak_power_kw": item["peak_power_kw"],
            "total_readings": item["total_readings"],
        }
        for date, item in sorted(daily.items())
    ]


def get_room_energy(
    start_time: str | None = None,
    end_time: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Calculate energy consumption for each room.
    """

    where, params = _build_filters(
        start_time, end_time,
        building_id=building_id
    )

    query = f"""
        SELECT
            sr.room_id,
            r.building_id,

            SUM(sr.energy_kwh) AS total_energy_kwh,

            AVG(sr.power_kw) AS average_power_kw,

            MAX(sr.power_kw) AS peak_power_kw,

            COUNT(*) AS total_readings

        FROM sensor_readings sr

        INNER JOIN rooms r
            ON sr.room_id = r.room_id

        {where}

        GROUP BY sr.room_id, r.building_id

        ORDER BY total_energy_kwh DESC;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_building_energy(
    start_time: str | None = None,
    end_time: str | None = None,
) -> list[dict[str, Any]]:
    """
    Calculate energy consumption for each building.
    """

    where, params = _build_filters(
        start_time, end_time
    )

    query = f"""
        SELECT
            b.building_id,
            b.building_name,

            COUNT(DISTINCT sr.room_id) AS active_rooms,

            COALESCE(SUM(sr.energy_kwh), 0)
                AS total_energy_kwh,

            AVG(sr.power_kw) AS average_power_kw,

            MAX(sr.power_kw) AS peak_power_kw,

            COUNT(sr.timestamp) AS total_readings

        FROM buildings b

        LEFT JOIN rooms r
            ON b.building_id = r.building_id

        LEFT JOIN sensor_readings sr
            ON r.room_id = sr.room_id

        {where}

        GROUP BY b.building_id, b.building_name

        ORDER BY total_energy_kwh DESC;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_hourly_energy(
    date: str,
    room_id: str | None = None,
    building_id: str | None = None,
) -> list[dict[str, Any]]:
    """
    Calculate energy consumption by hour for a specific date.

    date format: YYYY-MM-DD
    """

    where, params = _build_filters(
        start_time=f"{date}T00:00:00",
        end_time=f"{date}T23:59:59.999999",
        room_id=room_id,
        building_id=building_id,
    )

    query = f"""
        SELECT
            SUBSTR(sr.timestamp, 12, 2) AS hour,

            SUM(sr.energy_kwh) AS total_energy_kwh,

            AVG(sr.power_kw) AS average_power_kw,

            MAX(sr.power_kw) AS peak_power_kw

        FROM sensor_readings sr

        {where}

        GROUP BY SUBSTR(sr.timestamp, 12, 2)

        ORDER BY hour;
    """

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_energy_summary(
    start_time: str | None = None,
    end_time: str | None = None,
) -> dict[str, Any]:
    """
    Generate overall energy KPIs.

    Returns:
    - total_energy_kwh
    - average_power_kw
    - peak_power_kw
    - total_readings
    - monitored_rooms
    """

    where, params = _build_filters(
        start_time, end_time
    )

    query = f"""
        SELECT
            COALESCE(SUM(sr.energy_kwh), 0)
                AS total_energy_kwh,

            COALESCE(AVG(sr.power_kw), 0)
                AS average_power_kw,

            COALESCE(MAX(sr.power_kw), 0)
                AS peak_power_kw,

            COUNT(*) AS total_readings,

            COUNT(DISTINCT sr.room_id)
                AS monitored_rooms

        FROM sensor_readings sr

        {where};
    """

    with get_connection() as conn:
        row = conn.execute(query, params).fetchone()

    return dict(row)


if __name__ == "__main__":

    print("=" * 65)
    print("SCEMS - ENERGY CONSUMPTION ANALYSIS")
    print("=" * 65)

    print("\n1. ENERGY SUMMARY")

    summary = get_energy_summary()

    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\n2. ENERGY BY BUILDING")

    for item in get_building_energy():
        print(
            item["building_name"],
            f"{item['total_energy_kwh']:.3f} kWh"
        )

    print("\n3. TOP 5 ROOMS BY ENERGY CONSUMPTION")

    for item in get_room_energy()[:5]:
        print(
            item["room_id"],
            f"{item['total_energy_kwh']:.3f} kWh"
        )

    print("\n4. DAILY ENERGY - FIRST 5 DAYS")

    for item in get_daily_energy()[:5]:
        print(
            item["date"],
            f"{item['total_energy_kwh']:.3f} kWh"
        )

    print("\n" + "=" * 65)
    print("ENERGY QUERY: SUCCESS")
