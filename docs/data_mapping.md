# SCEMS – Data Mapping Document

**Project:** CSE3051-CK05-SCEMS  
**Dataset Version:** V1.0  
**Database:** SQLite  
**Status:** DB01 – Data Analysis

## 1. Overview

The SCEMS dataset contains synthetic IoT sensor measurements for a smart campus energy management system.

- Buildings: 3
- Rooms: 30
- Duration: 8 weeks
- Sampling interval: 5 minutes
- Expected sensor samples: 483,840
- Clean sensor records: 483,693
- Ground Truth records: 483,840
- Simulated events: 300
- Random seed: 2026

## 2. Source Data Mapping

| Source File | Target Entity | Description |
|---|---|---|
| toa_nha.csv | BUILDINGS | Building information |
| phong_hoc.csv | ROOMS | Classroom information |
| thoi_khoa_bieu.csv | SCHEDULES | Classroom schedules |
| cam_bien_clean.csv | SENSOR_READINGS | Clean sensor measurements |
| events.csv | GROUND_TRUTH_EVENTS | Synthetic event labels |
| ground_truth.csv | GROUND_TRUTH_READINGS | Evaluation reference data |
| gia_dien.csv | ELECTRICITY_TARIFFS | Electricity pricing |
| tap_nho.csv | SQL_TEST_FIXTURES | SQL validation samples |

## 3. Entity Definitions

### 3.1 BUILDINGS

Source: data/raw/toa_nha.csv

| Field | Data Type | Constraint |
|---|---|---|
| building_id | TEXT | PRIMARY KEY |
| building_name | TEXT | NOT NULL |

### 3.2 ROOMS

Source: data/raw/phong_hoc.csv

| Field | Data Type | Constraint |
|---|---|---|
| room_id | TEXT | PRIMARY KEY |
| building_id | TEXT | FOREIGN KEY |
| capacity | INTEGER | NOT NULL |
| area_m2 | REAL | NOT NULL |
| ac_kw | REAL | NOT NULL |
| light_kw | REAL | NOT NULL |
| other_kw | REAL | NOT NULL |
| base_kw | REAL | NOT NULL |

Relationship: BUILDINGS (1) to ROOMS (N).

### 3.3 SCHEDULES

Source: data/raw/thoi_khoa_bieu.csv

| Field | Data Type | Constraint |
|---|---|---|
| room_id | TEXT | PRIMARY KEY, FOREIGN KEY |
| start_time | TEXT | COMPOSITE PRIMARY KEY |
| end_time | TEXT | NOT NULL |
| expected_students | INTEGER | NOT NULL |

Proposed composite primary key: (room_id, start_time).

### 3.4 SENSOR_READINGS

Source: data/processed/cam_bien_clean.csv

| Field | Data Type | Constraint |
|---|---|---|
| timestamp | TEXT | COMPOSITE PRIMARY KEY |
| room_id | TEXT | COMPOSITE PRIMARY KEY, FOREIGN KEY |
| power_kw | REAL | NOT NULL |
| energy_kwh | REAL | NOT NULL |
| temperature_c | REAL | NOT NULL |
| outdoor_temp_c | REAL | NOT NULL |
| humidity_pct | REAL | NOT NULL |
| occupancy_count | INTEGER | NOT NULL |
| scheduled | INTEGER | CHECK 0 OR 1 |
| ac_on | INTEGER | CHECK 0 OR 1 |
| light_on | INTEGER | CHECK 0 OR 1 |
| sensor_status | TEXT | NOT NULL |

Proposed composite primary key: (room_id, timestamp).

The building_id field is omitted from the normalized table because it can be obtained through ROOMS.

Energy conversion:

energy_kwh = power_kw * 5 / 60

### 3.5 GROUND_TRUTH_EVENTS

Source: data/labels/events.csv

| Field | Data Type | Constraint |
|---|---|---|
| event_id | TEXT | PRIMARY KEY |
| room_id | TEXT | FOREIGN KEY |
| event_type | TEXT | NOT NULL |
| start_time | TEXT | NOT NULL |
| end_time | TEXT | NOT NULL |
| week | INTEGER | NOT NULL |
| split | TEXT | NOT NULL |
| duration_minutes | INTEGER | NOT NULL |
| is_waste | INTEGER | NOT NULL |
| is_power_anomaly | INTEGER | NOT NULL |
| excess_energy_kwh | REAL | NOT NULL |

This table contains synthetic ground-truth labels and must not be exposed to operational AI inference.

### 3.6 ELECTRICITY_TARIFFS

Source: data/raw/gia_dien.csv

| Field | Data Type | Constraint |
|---|---|---|
| tariff_id | TEXT | PRIMARY KEY |
| customer_type | TEXT | NOT NULL |
| voltage_band | TEXT | NOT NULL |
| min_kwh_inclusive | REAL | NOT NULL |
| max_kwh_exclusive | REAL | NULLABLE |
| price_vnd_kwh | REAL | NOT NULL |
| effective_from | TEXT | NOT NULL |
| vat_included | INTEGER | NOT NULL |
| usage | TEXT | NOT NULL |

### 3.7 GROUND_TRUTH_READINGS

Source: data/labels/ground_truth.csv

| Field | Data Type | Constraint |
|---|---|---|
| timestamp | TEXT | COMPOSITE PRIMARY KEY |
| room_id | TEXT | COMPOSITE PRIMARY KEY |
| true_occupancy | INTEGER | NOT NULL |
| true_temperature_c | REAL | NOT NULL |
| normal_power_kw | REAL | NOT NULL |

Composite primary key: (room_id, timestamp).

This entity is reserved for offline evaluation.

## 4. Data Integrity Validation

| Validation | Result |
|---|---|
| Duplicate schedule keys | 0 |
| Duplicate ground-truth keys | 0 |
| Ground-truth records | 483,840 |
| Unique ground-truth keys | 483,840 |
| Clean sensor records | 483,693 |
| Clean sensor status OK | 483,693 |

## 5. Database Design Decisions

1. Use SQLite as the initial database engine.
2. Use TEXT for ISO 8601 timestamps with timezone offsets.
3. Use composite primary keys for time-series readings.
4. Use foreign keys to maintain referential integrity.
5. Separate operational data from evaluation ground truth.
6. Keep SQL test fixtures separate from production entities.
7. Add indexes for room_id and timestamp-based queries.

## 6. Pending Validation

- Validate schedule interval overlaps.
- Validate expected_students against room capacity.
- Validate all room and building foreign keys.
- Validate event intervals and event references.
- Confirm tariff selection rules.
- Verify database ingestion and idempotency.

## 7. Limitations

This dataset is synthetic. Its results do not establish real-world energy savings or actual campus operating conditions.