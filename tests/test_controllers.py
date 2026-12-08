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


if __name__ == "__main__":
    unittest.main()

