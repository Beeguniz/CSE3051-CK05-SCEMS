"""Evaluate operational detector events against offline ground truth."""

import csv
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from app.queries.waste_queries import VALID_EVENT_TYPES, detect_events
from app.detection.power_baseline import DEFAULT_MULTIPLIER


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _overlap_ratio(left: dict[str, Any], right: dict[str, Any]) -> float:
    start = max(_time(left["start_time"]), _time(right["start_time"]))
    end = min(_time(left["end_time"]), _time(right["end_time"]))
    if end <= start:
        return 0.0
    overlap = (end - start).total_seconds()
    left_duration = (_time(left["end_time"]) - _time(left["start_time"])).total_seconds()
    right_duration = (_time(right["end_time"]) - _time(right["start_time"])).total_seconds()
    return overlap / max(left_duration, right_duration, 1.0)


def load_ground_truth(path: Path, split: str = "test") -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return [
        row for row in rows
        if row["split"] == split and row["event_type"] in VALID_EVENT_TYPES
    ]


def _match(detected: list[dict[str, Any]], truth: list[dict[str, Any]], min_overlap: float) -> dict[str, int]:
    if not 0 < min_overlap <= 1:
        raise ValueError('overlap must be in (0, 1]')
    candidates = []
    for detected_index, prediction in enumerate(detected):
        for truth_index, expected in enumerate(truth):
            if prediction['event_type'] == expected['event_type'] and prediction["room_id"] == expected["room_id"] and _overlap_ratio(prediction, expected) >= min_overlap:
                candidates.append((_overlap_ratio(prediction, expected), detected_index, truth_index))
    matched_detected, matched_truth = set(), set()
    for _, detected_index, truth_index in sorted(candidates, reverse=True):
        if detected_index not in matched_detected and truth_index not in matched_truth:
            matched_detected.add(detected_index)
            matched_truth.add(truth_index)
    return {
        "tp": len(matched_detected),
        "fp": len(detected) - len(matched_detected),
        "fn": len(truth) - len(matched_truth),
    }


def evaluate_detection(
    ground_truth_path: Path,
    split: str = "test",
    min_overlap: float = 0.5,
    min_duration_minutes: int | None = None,
    power_spike_factor: float = DEFAULT_MULTIPLIER,
) -> dict[str, Any]:
    if not 0 < min_overlap <= 1:
        raise ValueError('overlap must be in (0, 1]')
    truth = load_ground_truth(ground_truth_path, split)
    if not truth:
        raise ValueError(f"No supported ground-truth events found for split={split!r}")

    with (ground_truth_path.parent.parent / 'processed' / f'{split}.csv').open(encoding='utf-8-sig', newline='') as stream:
        samples = list(csv.DictReader(stream))
    start = min(row['timestamp'] for row in samples)
    end = (_time(max(row['timestamp'] for row in samples)) + timedelta(minutes=5)).isoformat()
    rooms = len({row['room_id'] for row in samples})
    weeks = (_time(end) - _time(start)).total_seconds() / (7 * 86400)
    per_type = {}
    total = {"tp": 0, "fp": 0, "fn": 0}

    for event_type in sorted(VALID_EVENT_TYPES):
        expected = [row for row in truth if row["event_type"] == event_type]
        detected = detect_events(
            event_type,
            start_time=start,
            end_time=end,
            min_duration_minutes=min_duration_minutes,
            power_spike_factor=power_spike_factor,
        )
        # Detector end_time is the start of its last five-minute sample.
        detected = [{**row, 'end_time': (_time(row['end_time']) + timedelta(minutes=5)).isoformat()} for row in detected]
        counts = _match(detected, expected, min_overlap)
        per_type[event_type] = {"ground_truth": len(expected), "detected": len(detected), **counts}
        for key in total:
            total[key] += counts[key]

    precision = total["tp"] / (total["tp"] + total["fp"]) if total["tp"] + total["fp"] else 0.0
    recall = total["tp"] / (total["tp"] + total["fn"]) if total["tp"] + total["fn"] else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "split": split,
        "window": {"start_time": start, "end_time": end},
        "overlap_threshold": min_overlap,
        "per_type": per_type,
        "waste_only": summarize_counts(per_type, ('AC_WASTE', 'LIGHT_WASTE', 'AFTER_HOURS'), rooms * weeks),
        "power_anomaly": summarize_counts(per_type, ('POWER_SPIKE',), rooms * weeks),
        "overall": {
            **total,
            "precision": round(precision, 6),
            "recall": round(recall, 6),
            "f1": round(f1, 6),
            "false_alarms_per_room_week": round(total["fp"] / rooms / weeks, 6),
        },
        "is_offline_evaluation": True,
    }


def summarize_counts(per_type, types, room_weeks):
    counts = {key: sum(per_type[t][key] for t in types) for key in ('tp', 'fp', 'fn')}
    tp, fp, fn = (counts[key] for key in ('tp', 'fp', 'fn'))
    return {**counts, 'precision': tp / (tp + fp) if tp + fp else None,
            'recall': tp / (tp + fn) if tp + fn else None,
            'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
            'false_alarms_per_room_week': fp / room_weeks}
