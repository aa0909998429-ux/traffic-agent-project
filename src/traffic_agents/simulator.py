from __future__ import annotations

from dataclasses import dataclass
import random

from .controllers import Controller
from .models import IntersectionState, NetworkState, Phase, RunMetrics, SignalAction
from .scenarios import Scenario


INTERSECTION_IDS = ("A", "B", "C", "D")
EAST_NEIGHBOR = {"A": "B", "C": "D"}
SOUTH_NEIGHBOR = {"A": "C", "B": "D"}


@dataclass(frozen=True)
class SimulationConfig:
    steps: int = 180
    queue_capacity: int = 36
    service_rate: int = 3
    transfer_ratio: float = 0.35


class FourIntersectionSimulator:
    """A deterministic-seed prototype that mirrors the future SUMO adapter API."""

    def __init__(
        self,
        scenario: Scenario,
        seed: int,
        config: SimulationConfig | None = None,
    ) -> None:
        self.scenario = scenario
        self.seed = seed
        self.config = config or SimulationConfig()
        self.random = random.Random(seed)
        self.step_number = 0
        self.queues = {
            intersection_id: {Phase.NS: 0, Phase.EW: 0}
            for intersection_id in INTERSECTION_IDS
        }
        self.phases = {intersection_id: Phase.NS for intersection_id in INTERSECTION_IDS}

    def _sample_count(self, rate: float) -> int:
        whole = int(rate)
        return whole + int(self.random.random() < rate - whole)

    def _downstream_ratio(self, intersection_id: str, direction: Phase) -> float:
        neighbor = (
            SOUTH_NEIGHBOR.get(intersection_id)
            if direction == Phase.NS
            else EAST_NEIGHBOR.get(intersection_id)
        )
        if neighbor is None:
            return 0.0
        return min(1.0, self.queues[neighbor][direction] / self.config.queue_capacity)

    def observe(self) -> NetworkState:
        intersections = {
            intersection_id: IntersectionState(
                intersection_id=intersection_id,
                ns_queue=self.queues[intersection_id][Phase.NS],
                ew_queue=self.queues[intersection_id][Phase.EW],
                phase=self.phases[intersection_id],
                ns_downstream_ratio=self._downstream_ratio(intersection_id, Phase.NS),
                ew_downstream_ratio=self._downstream_ratio(intersection_id, Phase.EW),
                incident_direction=self.scenario.incident_at(
                    self.step_number, intersection_id
                ),
                emergency_direction=self.scenario.emergency_at(
                    self.step_number, intersection_id
                ),
            )
            for intersection_id in INTERSECTION_IDS
        }
        return NetworkState(self.step_number, intersections)

    def _add_arrivals(self) -> int:
        arrived = 0
        for intersection_id in INTERSECTION_IDS:
            for direction, base_rate in (
                (Phase.NS, self.scenario.ns_arrival_rate),
                (Phase.EW, self.scenario.ew_arrival_rate),
            ):
                location_factor = 1.0 + 0.08 * INTERSECTION_IDS.index(intersection_id)
                count = self._sample_count(base_rate * location_factor)
                available = self.config.queue_capacity - self.queues[intersection_id][direction]
                accepted = min(count, max(0, available))
                self.queues[intersection_id][direction] += accepted
                arrived += accepted
        return arrived

    def _apply_actions(
        self,
        actions: dict[str, SignalAction],
        metrics: RunMetrics,
    ) -> None:
        for intersection_id in INTERSECTION_IDS:
            action = actions[intersection_id]
            if action.phase != self.phases[intersection_id]:
                metrics.phase_switches += 1
            self.phases[intersection_id] = action.phase

    def _serve_queues(self, metrics: RunMetrics) -> None:
        transfers: list[tuple[str, Phase, int]] = []
        for intersection_id in INTERSECTION_IDS:
            direction = self.phases[intersection_id]
            incident = self.scenario.incident_at(self.step_number, intersection_id)
            capacity = 1 if incident == direction else self.config.service_rate
            desired = min(capacity, self.queues[intersection_id][direction])

            neighbor = (
                SOUTH_NEIGHBOR.get(intersection_id)
                if direction == Phase.NS
                else EAST_NEIGHBOR.get(intersection_id)
            )
            transfer = 0
            if neighbor is not None and desired:
                transfer = sum(
                    1 for _ in range(desired) if self.random.random() < self.config.transfer_ratio
                )
                available = self.config.queue_capacity - self.queues[neighbor][direction]
                if transfer > available:
                    metrics.blocked_departures += transfer - max(0, available)
                    desired -= transfer - max(0, available)
                    transfer = max(0, available)

            self.queues[intersection_id][direction] -= desired
            boundary_departures = desired - transfer
            metrics.departed += boundary_departures
            if neighbor is not None and transfer:
                transfers.append((neighbor, direction, transfer))

        for neighbor, direction, count in transfers:
            self.queues[neighbor][direction] += count

    def run(self, controller: Controller) -> RunMetrics:
        metrics = RunMetrics(
            controller=controller.name,
            scenario=self.scenario.name,
            seed=self.seed,
        )
        for step in range(self.config.steps):
            self.step_number = step
            metrics.arrived += self._add_arrivals()
            state = self.observe()
            metrics.total_wait += sum(
                intersection.total_queue for intersection in state.intersections.values()
            )
            metrics.max_queue = max(
                metrics.max_queue,
                *(intersection.total_queue for intersection in state.intersections.values()),
            )
            actions = controller.decide(state)
            if set(actions) != set(INTERSECTION_IDS):
                raise ValueError("controller must return one action for every intersection")
            self._apply_actions(actions, metrics)
            self._serve_queues(metrics)
            metrics.steps += 1
        return metrics

