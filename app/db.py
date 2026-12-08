
import sqlite3
from pathlib import Path


# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Database location
DATABASE_PATH = BASE_DIR / "data" / "scems.db"

# Schema location
SCHEMA_PATH = BASE_DIR / "app" / "database" / "schema.sql"


def get_connection():
    """
    Create a SQLite database connection.
    Foreign key enforcement is enabled for each connection.
    """

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    conn = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")

    return conn


def initialize_database():
    """
    Initialize SCEMS database using schema.sql.
    """

    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(
            f"Schema file not found: {SCHEMA_PATH}"
        )

    schema = SCHEMA_PATH.read_text(
        encoding="utf-8"
    )

    with get_connection() as conn:
        conn.executescript(schema)

    print("SCEMS DATABASE INITIALIZED")
    print(f"Database: {DATABASE_PATH}")


def check_database():
    """
    Verify database tables and foreign key configuration.
    """

    with get_connection() as conn:

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        foreign_keys = conn.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

        integrity = conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0]

        print("TABLES:")
        for table in tables:
            print("-", table["name"])

        print("Foreign keys enabled:", foreign_keys)
        print("Integrity check:", integrity)

        required_tables = {
            "buildings",
            "rooms",
            "schedules",
            "sensor_readings",
            "electricity_tariffs",
            "alerts",
            "weekly_reports",
            "automation_runs",
        }
        actual_tables = {table["name"] for table in tables}
        return (
            required_tables.issubset(actual_tables)
            and foreign_keys == 1
            and integrity == "ok"
        )


if __name__ == "__main__":

    initialize_database()

    if check_database():
        print("\nDATABASE VALIDATION: PASS")
    else:
        print("\nDATABASE VALIDATION: FAIL")
