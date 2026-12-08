"""Evaluate rule-based waste detection on a locked dataset split."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.detection.evaluator import evaluate_detection


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", default="test", choices=("train", "validation", "test"))
    parser.add_argument("--overlap", type=float, default=0.5)
    args = parser.parse_args()
    result = evaluate_detection(ROOT / "data" / "labels" / "events.csv", args.split, args.overlap)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
