"""
SCEMS CSV Data Importer V1.1
Run from project root:
    python scripts/nap_du_lieu.py
Optional:
    python scripts/nap_du_lieu.py --batch-size 5000

Imports all five operational CSV sources in one atomic transaction.
The importer refuses to run if any target table already contains rows.
"""

import argparse
import csv
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATABASE_PATH = DATA_DIR / "scems.db"
DEFAULT_BATCH_SIZE = 5000

CONFIG = [
    {
        "table": "buildings",
        "path": DATA_DIR / "raw" / "toa_nha.csv",
        "headers": ["building_id", "building_name"],
        "sql": "INSERT INTO buildings (building_id, building_name) VALUES (?, ?)",
        "convert": lambda r: (required(r, "building_id"), required(r, "building_name")),
    },
    {
        "table": "rooms",
        "path": DATA_DIR / "raw" / "phong_hoc.csv",
        "headers": ["room_id", "building_id", "capacity", "area_m2", "ac_kw", "light_kw", "other_kw", "base_kw"],
        "sql": """INSERT INTO rooms
            (room_id, building_id, capacity, area_m2, ac_kw, light_kw, other_kw, base_kw)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        "convert": lambda r: (
            required(r, "room_id"), required(r, "building_id"),
            as_int(r, "capacity"), as_float(r, "area_m2"),
            as_float(r, "ac_kw"), as_float(r, "light_kw"),
            as_float(r, "other_kw"), as_float(r, "base_kw"),
        ),
    },
    {
        "table": "schedules",
        "path": DATA_DIR / "raw" / "thoi_khoa_bieu.csv",
        "headers": ["room_id", "start_time", "end_time", "expected_students"],
        "sql": """INSERT INTO schedules
            (room_id, start_time, end_time, expected_students)
            VALUES (?, ?, ?, ?)""",
        "convert": lambda r: (
            required(r, "room_id"), required(r, "start_time"),
            required(r, "end_time"), as_int(r, "expected_students"),
        ),
    },
    {
        "table": "sensor_readings",
        "path": DATA_DIR / "processed" / "cam_bien_clean.csv",
        "headers": [
            "timestamp", "room_id", "building_id", "power_kw", "energy_kwh",
            "temperature_c", "outdoor_temp_c", "humidity_pct",
            "occupancy_count", "scheduled", "ac_on", "light_on", "sensor_status"
        ],
        "sql": """INSERT INTO sensor_readings
            (room_id, timestamp, power_kw, energy_kwh, temperature_c,
             outdoor_temp_c, humidity_pct, occupancy_count, scheduled,
             ac_on, light_on, sensor_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        # building_id is checked for consistency, then derived through rooms.
        "convert": lambda r: (
            required(r, "room_id"), required(r, "timestamp"),
            as_float(r, "power_kw"), as_float(r, "energy_kwh"),
            as_float(r, "temperature_c"), as_float(r, "outdoor_temp_c"),
            as_float(r, "humidity_pct"), as_int(r, "occupancy_count"),
            as_int(r, "scheduled"), as_int(r, "ac_on"),
            as_int(r, "light_on"), required(r, "sensor_status"),
        ),
    },
    {
        "table": "electricity_tariffs",
        "path": DATA_DIR / "raw" / "gia_dien.csv",
        "headers": [
            "tariff_id", "customer_type", "voltage_band",
            "min_kwh_inclusive", "max_kwh_exclusive", "price_vnd_kwh",
            "effective_from", "vat_included", "usage"
        ],
        "sql": """INSERT INTO electricity_tariffs
            (tariff_id, customer_type, voltage_band, min_kwh_inclusive,
             max_kwh_exclusive, price_vnd_kwh, effective_from, vat_included, usage)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        "convert": lambda r: (
            required(r, "tariff_id"), required(r, "customer_type"),
            required(r, "voltage_band"), as_float(r, "min_kwh_inclusive"),
            optional_float(r, "max_kwh_exclusive"),
            as_float(r, "price_vnd_kwh"), required(r, "effective_from"),
            as_int(r, "vat_included"), required(r, "usage"),
        ),
    },
]


def required(row, field):
    value = row.get(field)
    if value is None or not value.strip():
        raise ValueError(f"Required field {field!r} is empty")
    return value.strip()


def as_int(row, field):
    value = required(row, field)
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{field!r} must be an integer, got {value!r}") from exc


def as_float(row, field):
    value = required(row, field)
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{field!r} must be numeric, got {value!r}") from exc


def optional_float(row, field):
    value = row.get(field)
    if value is None or not value.strip():
        return None
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{field!r} must be numeric or empty, got {value!r}") from exc


def validate_sources():
    for item in CONFIG:
        path = item["path"]
        if not path.is_file():
            raise FileNotFoundError(f"Source file not found: {path}")
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            headers = next(csv.reader(f), None)
        if headers != item["headers"]:
            raise ValueError(
                f"Header mismatch in {path.name}\n"
                f"Expected: {item['headers']}\nActual:   {headers}"
            )


def iter_batches(item, batch_size):
    path = item["path"]
    batch = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                # Verify the denormalized building_id in sensor CSV.
                if item["table"] == "sensor_readings":
                    # Checked against room/building mapping by SQL precheck below.
                    required(row, "building_id")
                batch.append(item["convert"](row))
            except Exception as exc:
                raise ValueError(f"{path.name}, CSV line {reader.line_num}: {exc}") from exc
            if len(batch) >= batch_size:
                yield batch
                batch = []
        if batch:
            yield batch


def count_rows(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def import_table(conn, item, batch_size):
    count = 0
    for batch in iter_batches(item, batch_size):
        conn.executemany(item["sql"], batch)
        count += len(batch)
    return count


def validate_sensor_building_mapping(conn):
    """Ensure each sensor source room/building pair agrees with ROOMS."""
    path = DATA_DIR / "processed" / "cam_bien_clean.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            expected = conn.execute(
                "SELECT building_id FROM rooms WHERE room_id = ?",
                (row["room_id"],)
            ).fetchone()
            if expected is None or expected[0] != row["building_id"]:
                raise ValueError(
                    f"{path.name}, CSV line {reader.line_num}: "
                    f"building_id mismatch for room {row['room_id']}"
                )


def validate_database(conn, counts):
    for table, expected in counts.items():
        actual = count_rows(conn, table)
        if actual != expected:
            raise RuntimeError(
                f"Row count mismatch in {table}: expected {expected}, actual {actual}"
            )

    fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
    if fk_errors:
        raise RuntimeError(f"Foreign-key violations: {fk_errors[:10]}")

    integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        raise RuntimeError(f"Integrity check failed: {integrity}")


def run(batch_size):
    if batch_size < 1:
        raise ValueError("batch-size must be at least 1")
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"Database not found: {DATABASE_PATH}. Run 'python -m app.db' first."
        )

    validate_sources()
    conn = sqlite3.connect(DATABASE_PATH, timeout=60)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 60000")
    counts = {}

    try:
        conn.execute("BEGIN IMMEDIATE")

        nonempty = [
            f"{item['table']}={count_rows(conn, item['table'])}"
            for item in CONFIG
            if count_rows(conn, item["table"]) != 0
        ]
        if nonempty:
            raise RuntimeError(
                "Import refused because target tables are not empty: "
                + ", ".join(nonempty)
                + ". This importer does not overwrite existing data."
            )

        for item in CONFIG:
            table = item["table"]
            print(f"Importing {table}...", flush=True)
            counts[table] = import_table(conn, item, batch_size)
            print(f"  {counts[table]:,} rows staged", flush=True)

        validate_sensor_building_mapping(conn)
        validate_database(conn, counts)
        conn.commit()
        return counts
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="SCEMS CSV to SQLite importer")
    parser.add_argument("--batch-size", type=int, default=DEFAULT_BATCH_SIZE)
    args = parser.parse_args()

    try:
        counts = run(args.batch_size)
        print("\n" + "=" * 48)
        print("SCEMS DATA IMPORT REPORT")
        print("=" * 48)
        total = 0
        for table, count in counts.items():
            print(f"{table:24s} {count:>12,}")
            total += count
        print("-" * 48)
        print(f"{'TOTAL':24s} {total:>12,}")
        print("Foreign key check: PASS")
        print("SQLite integrity check: PASS")
        print("Transaction: COMMITTED")
        print("IMPORT: PASS")
        return 0
    except Exception as exc:
        print("\nIMPORT: FAILED")
        print(f"Reason: {exc}")
        print("Transaction: ROLLED BACK (if transaction had started)")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
