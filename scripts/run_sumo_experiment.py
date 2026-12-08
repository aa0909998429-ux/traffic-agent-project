from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
FORMAL_SCENARIOS = ("normal", "peak", "incident", "left_turn")


def find_sumo_home() -> Path:
    candidates: list[Path] = []
    if os.environ.get("SUMO_HOME"):
        candidates.append(Path(os.environ["SUMO_HOME"]))
    candidates.extend(
        [
            ROOT / ".tools" / "sumo-win64-1.28.0",
            ROOT / ".tools" / "sumo-1.28.0",
        ]
    )
    for candidate in candidates:
        if (candidate / "bin" / "sumo.exe").exists() and (candidate / "tools").exists():
            return candidate
    raise FileNotFoundError(
        "找不到 SUMO。請設定 SUMO_HOME，或把可攜版解壓縮到 "
        ".tools/sumo-win64-1.28.0。"
    )


SUMO_HOME = find_sumo_home()
os.environ["SUMO_HOME"] = str(SUMO_HOME)
sys.path.insert(0, str(SUMO_HOME / "tools"))

import traci  # noqa: E402

from traffic_agents.controllers import (  # noqa: E402
    FixedTimeController,
    MultiAgentController,
    SingleAgentController,
)
from traffic_agents.experiment import write_csv  # noqa: E402
from traffic_agents.sumo_simulator import (  # noqa: E402
    SUMO_SCENARIOS,
    SumoSimulationConfig,
    SumoTrafficSimulator,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run real SUMO controller comparisons")
    parser.add_argument("--steps", type=int, default=600)
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument(
        "--scenarios",
        nargs="+",
        choices=tuple(SUMO_SCENARIOS),
        default=list(FORMAL_SCENARIOS),
    )
    parser.add_argument(
        "--controllers",
        nargs="+",
        choices=("fixed_time", "single_agent", "multi_agent"),
        default=["fixed_time", "single_agent", "multi_agent"],
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "results" / "sumo_summary.csv",
    )
    parser.add_argument(
        "--trace-output",
        type=Path,
        help="Optional JSON file containing bounded, real controller decision traces.",
    )
    return parser.parse_args()


def make_controller(name: str):
    if name == "fixed_time":
        return FixedTimeController(phase_length=30)
    if name == "single_agent":
        return SingleAgentController()
    if name == "multi_agent":
        return MultiAgentController()
    raise ValueError(f"unknown controller: {name}")


def main() -> None:
    args = parse_args()
    results = []
    trace_runs: list[dict[str, object]] = []
    for scenario_name in args.scenarios:
        for seed in args.seeds:
            for controller_name in args.controllers:
                simulator = SumoTrafficSimulator(
                    traci=traci,
                    sumo_binary=SUMO_HOME / "bin" / "sumo.exe",
                    config_path=ROOT / "sumo" / "four_intersections.sumocfg",
                    scenario=SUMO_SCENARIOS[scenario_name],
                    seed=seed,
                    config=SumoSimulationConfig(steps=args.steps),
                )
                result = simulator.run(make_controller(controller_name))
                results.append(result)
                if args.trace_output is not None:
                    trace_runs.append(
                        {
                            "scenario": scenario_name,
                            "seed": seed,
                            "controller": controller_name,
                            "traces": simulator.decision_traces,
                        }
                    )
                print(
                    f"{scenario_name:8s} seed={seed} {controller_name:12s} "
                    f"wait={result.average_wait_per_step:.2f} "
                    f"throughput={result.throughput_ratio:.3f}"
                )
    write_csv(results, args.output)
    if args.trace_output is not None:
        args.trace_output.parent.mkdir(parents=True, exist_ok=True)
        args.trace_output.write_text(
            json.dumps(trace_runs, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(f"completed {len(results)} SUMO runs")
    print(f"results: {args.output.resolve()}")


if __name__ == "__main__":
    main()
