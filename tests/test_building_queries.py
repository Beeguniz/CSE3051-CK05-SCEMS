
import pytest

from app.db import get_connection

from app.queries.building_queries import (
    get_building_overview,
    get_rooms_by_building,
    get_building_details,
)


def test_get_building_overview(test_database):
    """Test overview of all buildings."""

    result = get_building_overview()

    assert len(result) == 1

    building = result[0]

    assert building["building_id"] == "B001"
    assert building["building_name"] == "Test Building"

    assert building["total_rooms"] == 1
    assert building["total_capacity"] == 40

    assert building["total_area_m2"] == pytest.approx(60.0)

    assert building["total_installed_power_kw"] == pytest.approx(4.1)


def test_get_rooms_by_building(test_database):
    """Test retrieving rooms belonging to a building."""

    result = get_rooms_by_building("B001")

    assert len(result) == 1

    room = result[0]

    assert room["room_id"] == "A101"
    assert room["building_id"] == "B001"
    assert room["building_name"] == "Test Building"

    assert room["capacity"] == 40
    assert room["area_m2"] == pytest.approx(60.0)

    assert room["installed_power_kw"] == pytest.approx(4.1)


def test_get_rooms_by_unknown_building(test_database):
    """Unknown building should return an empty list."""

    result = get_rooms_by_building("UNKNOWN")

    assert result == []


def test_get_building_details(test_database):
    """Test detailed building information."""

    result = get_building_details("B001")

    assert result is not None

    assert result["building_id"] == "B001"
    assert result["building_name"] == "Test Building"

    assert result["total_rooms"] == 1
    assert result["total_capacity"] == 40

    assert result["total_area_m2"] == pytest.approx(60.0)

    assert result["total_installed_power_kw"] == pytest.approx(4.1)


def test_get_building_details_unknown(test_database):
    """Unknown building should return None."""

    result = get_building_details("UNKNOWN")

    assert result is None


def test_empty_building_overview(test_database):
    """Building without rooms should return zero metrics."""

    conn = get_connection()

    try:
        conn.execute(
            """
            INSERT INTO buildings (
                building_id,
                building_name
            )
            VALUES (?, ?)
            """,
            ("B002", "Empty Building")
        )
        conn.commit()

    finally:
        conn.close()

    result = get_building_details("B002")

    assert result is not None
    assert result["total_rooms"] == 0
    assert result["total_capacity"] == 0
    assert result["total_area_m2"] == 0
    assert result["total_installed_power_kw"] == 0
