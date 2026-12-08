"""Robust power baseline fitted exclusively on train sensor features."""
from collections import defaultdict
from statistics import median
from functools import lru_cache
from pathlib import Path
import csv

DEFAULT_MULTIPLIER = 6.0
DEFAULT_MINUTES = 5


@lru_cache(maxsize=1)
def operational_baseline():
    path = Path(__file__).resolve().parents[2] / 'data/processed/train.csv'
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return fit(csv.DictReader(stream))


def is_spike(row, multiplier=DEFAULT_MULTIPLIER):
    if multiplier <= 0:
        raise ValueError('multiplier must be positive')
    stats = operational_baseline().get(key(row))
    return row['sensor_status'] == 'OK' and stats is not None and float(row['power_kw']) > stats[0] + multiplier * stats[1]


def key(row):
    return (row['room_id'], int(row['ac_on']), int(row['light_on']))


def fit(rows):
    groups = defaultdict(list)
    for row in rows:
        if row['sensor_status'] == 'OK':
            groups[key(row)].append(float(row['power_kw']))
    result = {}
    for group, values in groups.items():
        center = median(values)
        scale = max(1.4826 * median(abs(v - center) for v in values), .05)
        result[group] = (center, scale)
    return result


def candidates(rows, baseline, multiplier):
    if multiplier <= 0:
        raise ValueError('multiplier must be positive')
    for row in rows:
        stats = baseline.get(key(row))
        if stats is None or row['sensor_status'] != 'OK':
            continue
        center, scale = stats
        power = float(row['power_kw'])
        if power > center + multiplier * scale:
            yield {**row, 'power_kw': power, 'event_type': 'POWER_SPIKE',
                   'estimated_waste_kw': 0}
