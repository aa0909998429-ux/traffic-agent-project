from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def find_sumo_home() -> Path:
    candidates: list[Path] = []
    if os.environ.get("SUMO_HOME"):
        candidates.append(Path(os.environ["SUMO_HOME"]))
    candidates.append(ROOT / ".tools" / "sumo-win64-1.28.0")
    for candidate in candidates:
        if (candidate / "bin" / "sumo-gui.exe").exists() and (candidate / "tools").exists():
            return candidate
    raise FileNotFoundError(
        "找不到 SUMO。請設定 SUMO_HOME，或把 Windows 可攜版解壓縮到 "
        ".tools/sumo-win64-1.28.0。"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Launch the classroom SUMO demo")
    parser.add_argument(
        "--controller",
        choices=("fixed_time", "single_agent", "multi_agent"),
        default="multi_agent",
    )
    parser.add_argument(
        "--scenario",
        choices=("normal", "peak", "incident", "left_turn", "rain", "event"),
        default="left_turn",
    )
    parser.add_argument("--steps", type=int, default=600)
    parser.add_argument("--seed", type=int, default=1)
    return parser.parse_args()


def make_controller(name: str):
    from traffic_agents.controllers import (
        FixedTimeController,
        MultiAgentController,
        SingleAgentController,
    )

    if name == "fixed_time":
        return FixedTimeController(phase_length=30)
    if name == "single_agent":
        return SingleAgentController()
    return MultiAgentController()


def main() -> None:
    args = parse_args()
    sumo_home = find_sumo_home()
    os.environ["SUMO_HOME"] = str(sumo_home)
    sys.path.insert(0, str(sumo_home / "tools"))

    import traci

    from traffic_agents.sumo_simulator import (
        SUMO_SCENARIOS,
        SumoSimulationConfig,
        SumoTrafficSimulator,
    )

    print(
        f"啟動 DEMO：controller={args.controller}, scenario={args.scenario}, "
        f"steps={args.steps}, seed={args.seed}"
    )
    simulator = SumoTrafficSimulator(
        traci=traci,
        sumo_binary=sumo_home / "bin" / "sumo-gui.exe",
        config_path=ROOT / "sumo" / "four_intersections.sumocfg",
        scenario=SUMO_SCENARIOS[args.scenario],
        seed=args.seed,
        config=SumoSimulationConfig(steps=args.steps),
    )
    result = simulator.run(make_controller(args.controller))
    print("\nDEMO 完成")
    print(f"平均每秒排隊車數：{result.average_wait_per_step:.2f}")
    print(f"最大單一路口排隊：{result.max_queue}")
    print(f"完成率：{result.throughput_ratio:.3f}")
    print(f"號誌切換次數：{result.phase_switches}")


if __name__ == "__main__":
    main()
