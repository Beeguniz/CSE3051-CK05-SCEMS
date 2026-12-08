"""Select on validation; --test explicitly performs a previously seen test re-evaluation."""
import argparse
import csv
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.detection.power_baseline import fit, candidates
from app.detection.evaluator import load_ground_truth, _match, summarize_counts
from app.queries.waste_queries import group_waste_events


def read(split):
    with (ROOT / 'data/processed' / f'{split}.csv').open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def score(rows, baseline, truth, multiplier, duration):
    events = group_waste_events(list(candidates(rows, baseline, multiplier)), duration)
    for event in events:
        event['end_time'] = (datetime.fromisoformat(event['end_time']) + timedelta(minutes=5)).isoformat()
    counts = _match(events, truth, .5)
    times = [datetime.fromisoformat(row['timestamp']) for row in rows]
    weeks = (max(times) + timedelta(minutes=5) - min(times)).total_seconds() / 604800
    exposure = len({row['room_id'] for row in rows}) * weeks
    return summarize_counts({'POWER_SPIKE': counts}, ['POWER_SPIKE'], exposure)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--test', action='store_true')
    args = parser.parse_args()
    baseline = fit(read('train'))
    rows = read('validation')
    truth = [r for r in load_ground_truth(ROOT / 'data/labels/events.csv', 'validation') if r['event_type'] == 'POWER_SPIKE']
    trials = []
    for multiplier in (3, 4, 6, 8, 10):
        for duration in (5, 10, 15, 20):
            metrics = score(rows, baseline, truth, multiplier, duration)
            trials.append(dict(multiplier=multiplier, duration=duration, cost=metrics['fp'] + metrics['fn'], **metrics))
    trials.sort(key=lambda r: (r['cost'], -r['recall'], r['multiplier'], r['duration']))
    selected = trials[0]
    output = {'method': 'room/AC/light median + k*MAD; scale floor 0.05 kW',
              'cost_assumption': 'FP=FN=1', 'validation_selected': selected}
    if args.test:
        truth = [r for r in load_ground_truth(ROOT / 'data/labels/events.csv', 'test') if r['event_type'] == 'POWER_SPIKE']
        output['previously_seen_test'] = score(read('test'), baseline, truth, selected['multiplier'], selected['duration'])
    print(json.dumps(output, indent=2))


if __name__ == '__main__':
    main()
