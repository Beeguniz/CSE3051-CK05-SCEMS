
import sqlite3
import pytest

from app import db as db_module
from app import auth


@pytest.fixture(autouse=True)
def disable_live_chat_planner(monkeypatch):
    """Keep unit tests deterministic and independent of a local Ollama process."""
    monkeypatch.setenv("SCEMS_CHAT_PLANNER", "deterministic")


def auth_headers(role: str = "admin") -> dict[str, str]:
    user = {"username": f"test-{role}", "role": role}
    return {"Authorization": f"Bearer {auth.create_access_token(user)}"}


@pytest.fixture
def test_database(tmp_path, monkeypatch):
    """
    Create an isolated temporary SQLite database
    for each test function.
    """

    # Redirect database path to temporary directory
    test_db_path = tmp_path / "scems_test.db"

    monkeypatch.setattr(
        db_module,
        "DATABASE_PATH",
        test_db_path
    )

    # Read production schema
    schema = db_module.SCHEMA_PATH.read_text(
        encoding="utf-8"
    )

    # Initialize temporary database
    conn = sqlite3.connect(
        test_db_path,
        timeout=30
    )

    conn.execute("PRAGMA foreign_keys = ON")

    try:
        conn.executescript(schema)

        # Seed building
        conn.execute(
            """
            INSERT INTO buildings (
                building_id,
                building_name
            )
            VALUES (?, ?)
            """,
            ("B001", "Test Building")
        )

        # Seed room
        conn.execute(
            """
            INSERT INTO rooms (
                room_id,
                building_id,
                capacity,
                area_m2,
                ac_kw,
                light_kw,
                other_kw,
                base_kw
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "A101",
                "B001",
                40,
                60.0,
                3.0,
                0.6,
                0.4,
                0.1
            )
        )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    yield test_db_path

    # Temporary database is isolated
    # and removed automatically by tmp_path.
