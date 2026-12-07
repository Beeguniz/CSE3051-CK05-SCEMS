
"""
SCEMS - Building Queries
Module: app/queries/building_queries.py

Responsibilities:
- Retrieve building overview.
- Retrieve rooms belonging to a building.
- Calculate building capacity, area and installed power.
"""

from typing import Any

from app.db import get_connection


def get_building_overview() -> list[dict[str, Any]]:
    """
    Return overview information for all buildings.

    Metrics:
    - Number of rooms
    - Total room capacity
    - Total floor area
    - Total installed power capacity
    """

    query = """
        SELECT
            b.building_id,
            b.building_name,

            COUNT(r.room_id) AS total_rooms,

            COALESCE(SUM(r.capacity), 0)
                AS total_capacity,

            COALESCE(SUM(r.area_m2), 0)
                AS total_area_m2,

            COALESCE(
                SUM(
                    r.ac_kw
                    + r.light_kw
                    + r.other_kw
                    + r.base_kw
                ), 0
            ) AS total_installed_power_kw

        FROM buildings b

        LEFT JOIN rooms r
            ON b.building_id = r.building_id

        GROUP BY
            b.building_id,
            b.building_name

        ORDER BY b.building_id;
    """

    with get_connection() as conn:
        rows = conn.execute(query).fetchall()

    return [dict(row) for row in rows]


def get_rooms_by_building(
    building_id: str
) -> list[dict[str, Any]]:
    """
    Return all rooms belonging to a specific building.
    """

    query = """
        SELECT
            r.room_id,
            r.building_id,
            b.building_name,
            r.capacity,
            r.area_m2,
            r.ac_kw,
            r.light_kw,
            r.other_kw,
            r.base_kw,

            (
                r.ac_kw
                + r.light_kw
                + r.other_kw
                + r.base_kw
            ) AS installed_power_kw

        FROM rooms r

        INNER JOIN buildings b
            ON r.building_id = b.building_id

        WHERE r.building_id = ?

        ORDER BY r.room_id;
    """

    with get_connection() as conn:
        rows = conn.execute(
            query,
            (building_id,)
        ).fetchall()

    return [dict(row) for row in rows]


def get_building_details(
    building_id: str
) -> dict[str, Any] | None:
    """
    Return detailed information for one building.
    Returns None if the building does not exist.
    """

    query = """
        SELECT
            b.building_id,
            b.building_name,

            COUNT(r.room_id) AS total_rooms,

            COALESCE(SUM(r.capacity), 0)
                AS total_capacity,

            COALESCE(SUM(r.area_m2), 0)
                AS total_area_m2,

            COALESCE(
                SUM(
                    r.ac_kw
                    + r.light_kw
                    + r.other_kw
                    + r.base_kw
                ), 0
            ) AS total_installed_power_kw

        FROM buildings b

        LEFT JOIN rooms r
            ON b.building_id = r.building_id

        WHERE b.building_id = ?

        GROUP BY
            b.building_id,
            b.building_name;
    """

    with get_connection() as conn:
        row = conn.execute(
            query,
            (building_id,)
        ).fetchone()

    return dict(row) if row else None


if __name__ == "__main__":

    print("=" * 60)
    print("SCEMS - BUILDING OVERVIEW")
    print("=" * 60)

    buildings = get_building_overview()

    for building in buildings:
        print(f"\nBuilding: {building['building_name']}")
        print(f"ID: {building['building_id']}")
        print(f"Rooms: {building['total_rooms']}")
        print(f"Capacity: {building['total_capacity']} students")
        print(f"Area: {building['total_area_m2']:.2f} m2")
        print(
            "Installed power:",
            f"{building['total_installed_power_kw']:.2f} kW"
        )

    print("\n" + "=" * 60)
    print("BUILDING QUERY: SUCCESS")
