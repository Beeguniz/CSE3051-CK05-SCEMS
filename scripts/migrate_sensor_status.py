"""Migrate sensor_readings to support explicit non-OK sensor states.

The migration preserves all existing rows and only replaces the SQLite table
constraint. It is intentionally explicit so production data is not modified
by a normal API startup.
"""

import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "scems.db"


CREATE_TABLE = """
CREATE TABLE sensor_readings_new (
    room_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    power_kw REAL NOT NULL CHECK (power_kw >= 0),
    energy_kwh REAL NOT NULL CHECK (energy_kwh >= 0),
    temperature_c REAL NOT NULL,
    outdoor_temp_c REAL NOT NULL,
    humidity_pct REAL NOT NULL CHECK (humidity_pct BETWEEN 0 AND 100),
    occupancy_count INTEGER NOT NULL CHECK (occupancy_count >= 0),
    scheduled INTEGER NOT NULL CHECK (scheduled IN (0, 1)),
    ac_on INTEGER NOT NULL CHECK (ac_on IN (0, 1)),
    light_on INTEGER NOT NULL CHECK (light_on IN (0, 1)),
    sensor_status TEXT NOT NULL CHECK (
        sensor_status IN ('OK', 'MISSING', 'INVALID', 'STALE', 'OCCUPANCY_FAULT')
    ),
    PRIMARY KEY (room_id, timestamp),
    FOREIGN KEY (room_id) REFERENCES rooms(room_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
)
"""


def migrate(database: Path = DATABASE) -> bool:
    with sqlite3.connect(database) as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        sql = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'sensor_readings'"
        ).fetchone()
        if not sql:
            raise RuntimeError("sensor_readings table does not exist")
        if "CHECK (sensor_status = 'OK')" not in sql[0]:
            return False
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(CREATE_TABLE)
        conn.execute(
            """INSERT INTO sensor_readings_new
            SELECT room_id, timestamp, power_kw, energy_kwh, temperature_c,
                   outdoor_temp_c, humidity_pct, occupancy_count, scheduled,
                   ac_on, light_on, sensor_status
            FROM sensor_readings"""
        )
        conn.execute("DROP TABLE sensor_readings")
        conn.execute("ALTER TABLE sensor_readings_new RENAME TO sensor_readings")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sensor_timestamp ON sensor_readings(timestamp)")
        conn.commit()
        return True


if __name__ == "__main__":
    print("Migrated sensor_readings:", migrate())
