from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from traffic_agents.controllers import MultiAgentController, SingleAgentController
from traffic_agents.models import IntersectionState, NetworkState, Phase


class ControllerTests(unittest.TestCase):
    def test_single_agent_prefers_longer_queue(self) -> None:
        state = NetworkState(
            step=0,
            intersections={
                "A": IntersectionState("A", 10, 2, Phase.NS, 0.0, 0.0),
            },
        )
        self.assertEqual(SingleAgentController().decide(state)["A"].phase, Phase.NS)

    def test_multi_agent_blocks_spillback(self) -> None:
        state = NetworkState(
            step=0,
            intersections={
                "A": IntersectionState("A", 12, 4, Phase.NS, 0.95, 0.0),
            },
        )
        self.assertEqual(MultiAgentController().decide(state)["A"].phase, Phase.EW)

    def test_emergency_has_priority(self) -> None:
        state = NetworkState(
            step=0,
            intersections={
                "A": IntersectionState(
                    "A",
                    1,
                    20,
                    Phase.EW,
                    0.0,
                    0.0,
                    emergency_direction=Phase.NS,
                ),
            },
        )
        self.assertEqual(MultiAgentController().decide(state)["A"].phase, Phase.NS)

    def test_multi_agent_aligns_a_local_near_tie_with_network_consensus(self) -> None:
        state = NetworkState(
            step=0,
            intersections={
                "A": IntersectionState("A", 4, 6, Phase.EW, 0.0, 0.0),
                "B": IntersectionState("B", 10, 2, Phase.NS, 0.0, 0.0),
                "C": IntersectionState("C", 9, 2, Phase.NS, 0.0, 0.0),
            },
        )
        self.assertEqual(MultiAgentController().decide(state)["A"].phase, Phase.NS)

    def test_single_agent_trace_exposes_perception_decision_and_action(self) -> None:
        state = NetworkState(
            step=15,
            intersections={
                "A": IntersectionState("A", 10, 2, Phase.NS, 0.2, 0.1),
            },
        )
        actions, trace = SingleAgentController().decide_with_trace(state)
        self.assertEqual(actions["A"].phase, Phase.NS)
        self.assertEqual(trace["policy"]["kind"], "rule_based_agent")
        self.assertEqual(trace["perception"][0]["ns_queue"], 10)
        self.assertEqual(trace["decisions"][0]["agent"], "global-agent")
        self.assertEqual(trace["actions"][0]["command"], "keep")

    def test_multi_agent_trace_records_coordinator_override(self) -> None:
        state = NetworkState(
            step=20,
            intersections={
                "A": IntersectionState("A", 12, 4, Phase.NS, 0.95, 0.0),
            },
        )
        actions, trace = MultiAgentController().decide_with_trace(state)
        self.assertEqual(actions["A"].phase, Phase.EW)
        self.assertEqual(trace["policy"]["kind"], "rule_based_multi_agent")
        self.assertTrue(trace["coordination"][0]["changed"])
        self.assertEqual(
            trace["coordination"][0]["message"],
            "coordinator prevented downstream spillback",
        )


if __name__ == "__main__":
    unittest.main()

