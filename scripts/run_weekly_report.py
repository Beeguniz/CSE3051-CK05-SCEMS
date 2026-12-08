"""Run the idempotent weekly report job once."""

import argparse
import json

from app.automation.scheduler import run_once


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--week-start", required=True)
    parser.add_argument("--building-id")
    args = parser.parse_args()
    result = run_once(args.week_start, args.building_id)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
