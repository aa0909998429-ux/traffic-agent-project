from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

from .controllers import FixedTimeController, MultiAgentController, SingleAgentController
from .models import RunMetrics
from .scenarios import SCENARIOS
from .simulator import FourIntersectionSimulator, SimulationConfig


CONTROLLER_FACTORIES = {
    "fixed_time": FixedTimeController,
    "single_agent": SingleAgentController,
    "multi_agent": MultiAgentController,
}


def run_experiment(
    steps: int,
    seeds: Iterable[int],
    scenario_names: Iterable[str] = ("normal", "peak", "incident"),
    controller_names: Iterable[str] = ("fixed_time", "single_agent", "multi_agent"),
) -> list[RunMetrics]:
    results: list[RunMetrics] = []
    for scenario_name in scenario_names:
        scenario = SCENARIOS[scenario_name]
        for seed in seeds:
            for controller_name in controller_names:
                simulator = FourIntersectionSimulator(
                    scenario=scenario,
                    seed=seed,
                    config=SimulationConfig(steps=steps),
                )
                controller = CONTROLLER_FACTORIES[controller_name]()
                results.append(simulator.run(controller))
    return results


def write_csv(results: list[RunMetrics], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [result.as_row() for result in results]
    if not rows:
        raise ValueError("cannot write an empty experiment")
    with output_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

