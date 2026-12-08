"""Validation-only search; output is a candidate, not a production update."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.detection.evaluator import evaluate_detection


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fp-cost', type=float, default=1)
    parser.add_argument('--fn-cost', type=float, default=1)
    args = parser.parse_args()
    if args.fp_cost <= 0 or args.fn_cost <= 0:
        parser.error('Costs must be positive')
    trials = []
    for duration in (10, 15, 20):
        for factor in (3, 4, 6, 8, 10):
            metrics = evaluate_detection(ROOT / 'data/labels/events.csv', 'validation', min_duration_minutes=duration, power_spike_factor=factor)['overall']
            trials.append(dict(duration=duration, factor=factor, cost=metrics['fp'] * args.fp_cost + metrics['fn'] * args.fn_cost, **metrics))
    trials.sort(key=lambda row: (row['cost'], -row['recall'], row['duration'], row['factor']))
    print(json.dumps({'split': 'validation', 'cost_assumption': vars(args), 'candidate': trials[0], 'trials': trials}, indent=2))


if __name__ == '__main__':
    main()
