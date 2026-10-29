from __future__ import annotations

import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from traffic_agents.experiment import run_experiment, write_csv  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run traffic controller comparisons")
    parser.add_argument("--steps", type=int, default=180)
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results" / "summary.csv",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    results = run_experiment(steps=args.steps, seeds=args.seeds)
    write_csv(results, args.output)
    print(f"completed {len(results)} runs")
    print(f"results: {args.output.resolve()}")


if __name__ == "__main__":
    main()

