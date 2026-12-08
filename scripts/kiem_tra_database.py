
import csv
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "scems.db"

EXPECTED = {
    "buildings": 3,
    "rooms": 30,
    "schedules": 3489,
    "sensor_readings": 483693,
    "electricity_tariffs": 7,
}


def source_count(path):
    with path.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        return sum(1 for _ in csv.DictReader(f))


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")

    print("=" * 55)
    print("SCEMS DATABASE AUDIT")
    print("=" * 55)

    passed = True

    for table, expected in EXPECTED.items():
        actual = conn.execute(
            f"SELECT COUNT(*) FROM {table}"
        ).fetchone()[0]

        status = "PASS" if actual == expected else "FAIL"

        if actual != expected:
            passed = False

        print(
            f"{table:24s} "
            f"{actual:>10,} / {expected:>10,} "
            f"{status}"
        )

    fk_errors = conn.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    print("\nForeign Key violations:", len(fk_errors))

    if fk_errors:
        passed = False

    integrity = conn.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0]

    print("Integrity check:", integrity)

    if integrity != "ok":
        passed = False

    # Check sensor data against source CSV
    sensor_source = source_count(
        BASE_DIR / "data" / "processed" / "cam_bien_clean.csv"
    )

    sensor_db = conn.execute(
        "SELECT COUNT(*) FROM sensor_readings"
    ).fetchone()[0]

    print("\nSensor source records:", sensor_source)
    print("Sensor database records:", sensor_db)

    if sensor_source != sensor_db:
        passed = False

    # Check unique time-series keys
    duplicate_keys = conn.execute("""
        SELECT COUNT(*)
        FROM (
            SELECT room_id, timestamp
            FROM sensor_readings
            GROUP BY room_id, timestamp
            HAVING COUNT(*) > 1
        )
    """).fetchone()[0]

    print("Duplicate sensor keys:", duplicate_keys)

    if duplicate_keys:
        passed = False

    print("\nFINAL RESULT:",
          "PASS" if passed else "FAIL")

    conn.close()


if __name__ == "__main__":
    main()
