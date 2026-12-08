from __future__ import annotations

from abc import ABC, abstractmethod

from .models import IntersectionState, NetworkState, Phase, SignalAction


class Controller(ABC):
    name: str

    @abstractmethod
    def decide(self, state: NetworkState) -> dict[str, SignalAction]:
        raise NotImplementedError


class FixedTimeController(Controller):
    name = "fixed_time"

    def __init__(self, phase_length: int = 5) -> None:
        self.phase_length = phase_length

    def decide(self, state: NetworkState) -> dict[str, SignalAction]:
        phase = Phase.NS if (state.step // self.phase_length) % 2 == 0 else Phase.EW
        return {
            intersection_id: SignalAction(phase, "fixed cycle")
            for intersection_id in state.intersections
        }


def _direction_score(local: IntersectionState, direction: Phase) -> float:
    if direction == Phase.NS:
        queue = local.ns_queue
        downstream = local.ns_downstream_ratio
    else:
        queue = local.ew_queue
        downstream = local.ew_downstream_ratio

    score = queue - 8.0 * downstream
    if local.incident_direction == direction:
        score -= 6.0
    if local.emergency_direction == direction:
        score += 30.0
    return score


class SingleAgentController(Controller):
    """One controller receives the complete network state and decides all signals."""

    name = "single_agent"

    def decide(self, state: NetworkState) -> dict[str, SignalAction]:
        actions: dict[str, SignalAction] = {}
        for intersection_id, local in state.intersections.items():
            ns_score = _direction_score(local, Phase.NS)
            ew_score = _direction_score(local, Phase.EW)
            phase = Phase.NS if ns_score >= ew_score else Phase.EW
            actions[intersection_id] = SignalAction(
                phase,
                f"global comparison ns={ns_score:.1f}, ew={ew_score:.1f}",
            )
        return actions


class LocalIntersectionAgent:
    def propose(self, local: IntersectionState) -> SignalAction:
        ns_score = _direction_score(local, Phase.NS)
        ew_score = _direction_score(local, Phase.EW)
        phase = Phase.NS if ns_score >= ew_score else Phase.EW
        return SignalAction(phase, f"local pressure ns={ns_score:.1f}, ew={ew_score:.1f}")


class CoordinationAgent:
    """Checks local proposals for spillback and emergency conflicts."""

    def __init__(self, consensus_margin: float = 4.0) -> None:
        self.consensus_margin = consensus_margin

    def coordinate(
        self,
        state: NetworkState,
        proposals: dict[str, SignalAction],
    ) -> dict[str, SignalAction]:
        coordinated: dict[str, SignalAction] = {}
        network_ns_score = sum(
            _direction_score(local, Phase.NS) for local in state.intersections.values()
        )
        network_ew_score = sum(
            _direction_score(local, Phase.EW) for local in state.intersections.values()
        )
        network_preference = Phase.NS if network_ns_score >= network_ew_score else Phase.EW
        for intersection_id, proposal in proposals.items():
            local = state.intersections[intersection_id]

            if local.emergency_direction is not None:
                coordinated[intersection_id] = SignalAction(
                    local.emergency_direction,
                    "coordinator emergency priority",
                )
                continue

            downstream_ratio = (
                local.ns_downstream_ratio if proposal.phase == Phase.NS else local.ew_downstream_ratio
            )
            opposite = Phase.EW if proposal.phase == Phase.NS else Phase.NS
            opposite_queue = local.ew_queue if opposite == Phase.EW else local.ns_queue

            if downstream_ratio >= 0.80 and opposite_queue > 0:
                coordinated[intersection_id] = SignalAction(
                    opposite,
                    "coordinator prevented downstream spillback",
                )
            elif proposal.phase != network_preference:
                ns_score = _direction_score(local, Phase.NS)
                ew_score = _direction_score(local, Phase.EW)
                if abs(ns_score - ew_score) <= self.consensus_margin:
                    coordinated[intersection_id] = SignalAction(
                        network_preference,
                        "coordinator aligned a near-tie with network corridor consensus",
                    )
                else:
                    coordinated[intersection_id] = proposal
            else:
                coordinated[intersection_id] = proposal
        return coordinated


class MultiAgentController(Controller):
    name = "multi_agent"

    def __init__(self) -> None:
        self.local_agent = LocalIntersectionAgent()
        self.coordinator = CoordinationAgent()

    def decide(self, state: NetworkState) -> dict[str, SignalAction]:
        proposals = {
            intersection_id: self.local_agent.propose(local)
            for intersection_id, local in state.intersections.items()
        }
        return self.coordinator.coordinate(state, proposals)

