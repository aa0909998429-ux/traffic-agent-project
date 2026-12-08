import sys
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from traffic_agents.models import Phase  # noqa: E402
from traffic_agents.sumo_simulator import (  # noqa: E402
    green_phase_index,
    phase_from_sumo_index,
    protected_left_phase_index,
    yellow_phase_index,
)


class SumoSignalMappingTests(unittest.TestCase):
    def test_sumo_phases_map_to_project_directions(self) -> None:
        self.assertEqual(phase_from_sumo_index(0), Phase.NS)
        self.assertEqual(phase_from_sumo_index(1), Phase.NS)
        self.assertEqual(phase_from_sumo_index(2), Phase.NS)
        self.assertEqual(phase_from_sumo_index(3), Phase.NS)
        self.assertEqual(phase_from_sumo_index(4), Phase.EW)
        self.assertEqual(phase_from_sumo_index(7), Phase.EW)

    def test_green_and_yellow_indices_are_consistent(self) -> None:
        self.assertEqual(green_phase_index(Phase.NS), 0)
        self.assertEqual(yellow_phase_index(Phase.NS), 1)
        self.assertEqual(protected_left_phase_index(Phase.NS), 2)
        self.assertEqual(green_phase_index(Phase.EW), 4)
        self.assertEqual(yellow_phase_index(Phase.EW), 5)
        self.assertEqual(protected_left_phase_index(Phase.EW), 6)


if __name__ == "__main__":
    unittest.main()
