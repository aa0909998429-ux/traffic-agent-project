from __future__ import annotations

from abc import ABC, abstractmethod

from .models import IntersectionState, NetworkState, Phase, SignalAction


class Controller(ABC):
    name: str

    @abstractmethod
    def decide(self, state: NetworkState) -> dict[str, SignalAction]:
        raise NotImplementedError

    def decide_with_trace(
        self, state: NetworkState
    ) -> tuple[dict[str, SignalAction], dict[str, object]]:
        """Return controller actions plus a JSON-ready explanation of the decision."""
        actions = self.decide(state)
        return actions, _build_trace(self.name, state, actions)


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
        actions, _trace = self.decide_with_trace(state)
        return actions

    def decide_with_trace(
        self, state: NetworkState
    ) -> tuple[dict[str, SignalAction], dict[str, object]]:
        proposals = {
            intersection_id: self.local_agent.propose(local)
            for intersection_id, local in state.intersections.items()
        }
        actions = self.coordinator.coordinate(state, proposals)
        trace = _build_trace(self.name, state, actions, proposals)
        return actions, trace


def _build_trace(
    controller_name: str,
    state: NetworkState,
    actions: dict[str, SignalAction],
    proposals: dict[str, SignalAction] | None = None,
) -> dict[str, object]:
    """Describe one real controller decision without claiming learned reasoning."""
    perception = []
    for intersection_id, local in state.intersections.items():
        perception.append(
            {
                "intersection": intersection_id,
                "current_phase": local.phase.value,
                "ns_queue": local.ns_queue,
                "ew_queue": local.ew_queue,
                "ns_downstream": round(local.ns_downstream_ratio, 2),
                "ew_downstream": round(local.ew_downstream_ratio, 2),
                "incident": local.incident_direction.value if local.incident_direction else None,
                "emergency": (
                    local.emergency_direction.value if local.emergency_direction else None
                ),
            }
        )

    if controller_name == "fixed_time":
        policy = {
            "kind": "fixed_cycle",
            "label": "固定週期，不讀取車流狀態",
            "agent_count": 0,
        }
        decisions = [
            {
                "agent": "timer",
                "intersection": intersection_id,
                "proposal": action.phase.value,
                "reason": action.reason,
            }
            for intersection_id, action in actions.items()
        ]
        coordination: list[dict[str, object]] = []
    elif controller_name == "single_agent":
        policy = {
            "kind": "rule_based_agent",
            "label": "規則式自主 Agent：集中讀取全路網",
            "agent_count": 1,
        }
        decisions = [
            {
                "agent": "global-agent",
                "intersection": intersection_id,
                "proposal": action.phase.value,
                "reason": action.reason,
            }
            for intersection_id, action in actions.items()
        ]
        coordination = []
    else:
        policy = {
            "kind": "rule_based_multi_agent",
            "label": "規則式多代理人：4 個在地 Agent + 1 個協調 Agent",
            "agent_count": 5,
        }
        proposals = proposals or actions
        decisions = [
            {
                "agent": f"local-{intersection_id}",
                "intersection": intersection_id,
                "proposal": proposals[intersection_id].phase.value,
                "reason": proposals[intersection_id].reason,
            }
            for intersection_id in actions
        ]
        coordination = []
        for intersection_id, action in actions.items():
            proposal = proposals[intersection_id]
            coordination.append(
                {
                    "intersection": intersection_id,
                    "from": proposal.phase.value,
                    "to": action.phase.value,
                    "changed": proposal.phase != action.phase,
                    "message": action.reason,
                }
            )

    action_rows = []
    for intersection_id, action in actions.items():
        current = state.intersections[intersection_id].phase
        action_rows.append(
            {
                "intersection": intersection_id,
                "current_phase": current.value,
                "target_phase": action.phase.value,
                "command": "switch" if action.phase != current else "keep",
                "reason": action.reason,
            }
        )

    return {
        "step": state.step,
        "controller": controller_name,
        "policy": policy,
        "perception": perception,
        "decisions": decisions,
        "coordination": coordination,
        "actions": action_rows,
    }

