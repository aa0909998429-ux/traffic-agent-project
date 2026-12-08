import sys
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from traffic_agents.signal_rules import (  # noqa: E402
    cycle_length_is_valid,
    pedestrian_clearance_seconds,
    protected_left_turn_is_safe,
    yellow_seconds_for_speed,
)


class SignalRuleTests(unittest.TestCase):
    def test_yellow_time_follows_speed_bands(self) -> None:
        self.assertEqual(yellow_seconds_for_speed(50), 3)
        self.assertEqual(yellow_seconds_for_speed(60), 4)
        self.assertEqual(yellow_seconds_for_speed(61), 5)

    def test_cycle_range(self) -> None:
        self.assertTrue(cycle_length_is_valid(30))
        self.assertTrue(cycle_length_is_valid(200))
        self.assertFalse(cycle_length_is_valid(29))

    def test_pedestrian_clearance_rounds_up(self) -> None:
        self.assertEqual(pedestrian_clearance_seconds(12.5, 1.0), 13)
        self.assertEqual(pedestrian_clearance_seconds(12.5, 0.8), 16)

    def test_protected_left_conflict_is_rejected(self) -> None:
        self.assertTrue(protected_left_turn_is_safe(False))
        self.assertFalse(protected_left_turn_is_safe(True))


if __name__ == "__main__":
    unittest.main()
