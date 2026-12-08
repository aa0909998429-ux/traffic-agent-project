from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("web_demo", ROOT / "scripts" / "web_demo.py")
assert SPEC and SPEC.loader
WEB_DEMO = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(WEB_DEMO)


class WebDemoTests(unittest.TestCase):
    def test_interactive_demo_accepts_weather_and_event_scenarios(self) -> None:
        self.assertTrue({"rain", "event"}.issubset(WEB_DEMO.SCENARIOS))

    def test_aggregate_results_contains_all_scenarios_and_controllers(self) -> None:
        summary = WEB_DEMO.aggregate_results()
        self.assertEqual(summary["runs"], 120)
        self.assertEqual(summary["seed_count"], 10)
        self.assertEqual(
            set(summary["scenarios"]), {"normal", "peak", "incident", "left_turn"}
        )
        for scenario in summary["scenarios"].values():
            self.assertEqual(
                set(scenario), {"fixed_time", "single_agent", "multi_agent"}
            )

    def test_aggregate_result_matches_formal_normal_multi_agent_mean(self) -> None:
        summary = WEB_DEMO.aggregate_results()
        normal_multi = summary["scenarios"]["normal"]["multi_agent"]
        self.assertEqual(normal_multi["average_queue"], 9.74)
        self.assertEqual(normal_multi["throughput"], 0.878)

    def test_left_turn_paired_comparison_exposes_multi_agent_tradeoff(self) -> None:
        summary = WEB_DEMO.aggregate_results()
        paired = summary["paired"]["left_turn"]
        self.assertEqual(paired["seed_count"], 10)
        self.assertEqual(paired["multi_queue_wins"], 6)
        self.assertEqual(paired["mean_queue_delta"], 0.12)
        self.assertEqual(paired["mean_switch_delta"], -7.6)
