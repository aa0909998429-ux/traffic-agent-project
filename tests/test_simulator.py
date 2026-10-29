from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from traffic_agents.controllers import FixedTimeController
from traffic_agents.scenarios import SCENARIOS
from traffic_agents.simulator import FourIntersectionSimulator, SimulationConfig


class SimulatorTests(unittest.TestCase):
    def test_run_is_reproducible_for_same_seed(self) -> None:
        config = SimulationConfig(steps=40)
        first = FourIntersectionSimulator(SCENARIOS["normal"], 7, config).run(
            FixedTimeController()
        )
        second = FourIntersectionSimulator(SCENARIOS["normal"], 7, config).run(
            FixedTimeController()
        )
        self.assertEqual(first.as_row(), second.as_row())

    def test_metrics_are_populated(self) -> None:
        metrics = FourIntersectionSimulator(
            SCENARIOS["peak"],
            3,
            SimulationConfig(steps=30),
        ).run(FixedTimeController())
        self.assertEqual(metrics.steps, 30)
        self.assertGreater(metrics.arrived, 0)
        self.assertGreater(metrics.total_wait, 0)
        self.assertGreaterEqual(metrics.max_queue, 0)


if __name__ == "__main__":
    unittest.main()

