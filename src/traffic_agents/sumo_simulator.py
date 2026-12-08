from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import random
from types import ModuleType
from typing import Callable

from .controllers import Controller
from .models import IntersectionState, NetworkState, Phase, RunMetrics
from .signal_rules import (
    MIN_ALL_RED_SECONDS,
    STARTUP_ALL_RED_SECONDS,
    yellow_seconds_for_speed,
)


INTERSECTION_IDS = ("A0", "A1", "B0", "B1")

ROUTE_DIRECTIONS = {
    "ew_bottom": Phase.EW,
    "we_bottom": Phase.EW,
    "ew_top": Phase.EW,
    "we_top": Phase.EW,
    "ns_left": Phase.NS,
    "sn_left": Phase.NS,
    "ns_right": Phase.NS,
    "sn_right": Phase.NS,
    "left0_to_top0": Phase.EW,
    "bottom0_to_left0": Phase.NS,
    "right0_to_bottom1": Phase.EW,
    "top1_to_right1": Phase.NS,
}

ROUTE_ENDPOINTS = {
    "ew_bottom": ("left0A0", "B0right0"),
    "we_bottom": ("right0B0", "A0left0"),
    "ew_top": ("left1A1", "B1right1"),
    "we_top": ("right1B1", "A1left1"),
    "ns_left": ("bottom0A0", "A1top0"),
    "sn_left": ("top0A1", "A0bottom0"),
    "ns_right": ("bottom1B0", "B1top1"),
    "sn_right": ("top1B1", "B0bottom1"),
    "left0_to_top0": ("left0A0", "A1top0"),
    "bottom0_to_left0": ("bottom0A0", "A0left0"),
    "right0_to_bottom1": ("right0B0", "B0bottom1"),
    "top1_to_right1": ("top1B1", "B1right1"),
}

TURN_ROUTES = {
    "left0_to_top0",
    "bottom0_to_left0",
    "right0_to_bottom1",
    "top1_to_right1",
}


@dataclass(frozen=True)
class SumoScenario:
    name: str
    ns_probability: float
    ew_probability: float
    incident_start: int | None = None
    incident_end: int | None = None
    incident_intersection: str | None = None
    incident_direction: Phase | None = None
    incident_lane: str | None = None
    turn_probability_multiplier: float = 0.35
    vehicle_type: str = "car"
    event_start: int | None = None
    event_end: int | None = None
    event_routes: tuple[str, ...] = ()
    event_multiplier: float = 1.0

    def event_active(self, step: int) -> bool:
        return (
            self.event_start is not None
            and self.event_end is not None
            and self.event_start <= step < self.event_end
        )

    def arrival_probability(self, route_id: str, direction: Phase, step: int) -> float:
        probability = self.ns_probability if direction == Phase.NS else self.ew_probability
        if route_id in TURN_ROUTES:
            probability *= self.turn_probability_multiplier
        if self.event_active(step) and route_id in self.event_routes:
            probability *= self.event_multiplier
        return min(0.95, probability)


SUMO_SCENARIOS = {
    "normal": SumoScenario("normal", ns_probability=0.08, ew_probability=0.08),
    "peak": SumoScenario("peak", ns_probability=0.18, ew_probability=0.16),
    "incident": SumoScenario(
        "incident",
        ns_probability=0.12,
        ew_probability=0.12,
        incident_start=180,
        incident_end=360,
        incident_intersection="A0",
        incident_direction=Phase.EW,
        incident_lane="A0B0_0",
    ),
    "left_turn": SumoScenario(
        "left_turn",
        ns_probability=0.11,
        ew_probability=0.11,
        turn_probability_multiplier=1.15,
    ),
    "rain": SumoScenario(
        "rain",
        ns_probability=0.11,
        ew_probability=0.11,
        vehicle_type="rain_car",
    ),
    "event": SumoScenario(
        "event",
        ns_probability=0.08,
        ew_probability=0.08,
        event_start=45,
        event_end=240,
        event_routes=("ew_top", "we_top", "ns_right", "sn_right", "top1_to_right1"),
        event_multiplier=2.6,
    ),
}


@dataclass(frozen=True)
class SumoSimulationConfig:
    steps: int = 600
    decision_interval: int = 5
    min_green: int = 10
    yellow_time: int = yellow_seconds_for_speed(50)
    all_red_time: int = MIN_ALL_RED_SECONDS
    startup_all_red_time: int = STARTUP_ALL_RED_SECONDS
    protected_left_time: int = 8
    protected_left_queue_threshold: int = 1
    incident_speed: float = 2.0


def phase_from_sumo_index(index: int) -> Phase:
    if index in (0, 1, 2, 3):
        return Phase.NS
    if index in (4, 5, 6, 7):
        return Phase.EW
    raise ValueError(f"unsupported SUMO traffic-light phase index: {index}")


def green_phase_index(phase: Phase) -> int:
    return 0 if phase == Phase.NS else 4


def yellow_phase_index(phase: Phase) -> int:
    return 1 if phase == Phase.NS else 5


def protected_left_phase_index(phase: Phase) -> int:
    return 2 if phase == Phase.NS else 6


def protected_left_yellow_index(phase: Phase) -> int:
    return 3 if phase == Phase.NS else 7


@dataclass(frozen=True)
class PendingTransition:
    source: Phase
    target: Phase
    stage: str
    end_step: int


class SumoTrafficSimulator:
    """Run the same controller interface against a real SUMO/TraCI network."""

    def __init__(
        self,
        traci: ModuleType,
        sumo_binary: Path,
        config_path: Path,
        scenario: SumoScenario,
        seed: int,
        config: SumoSimulationConfig | None = None,
        on_step: Callable[[ModuleType, int], None] | None = None,
    ) -> None:
        self.traci = traci
        self.sumo_binary = sumo_binary
        self.config_path = config_path
        self.scenario = scenario
        self.seed = seed
        self.config = config or SumoSimulationConfig()
        self.on_step = on_step
        self.random = random.Random(seed)
        self.step_number = 0
        self.vehicle_counter = 0
        self.pending_green: dict[str, PendingTransition] = {}
        self.green_since = {intersection_id: 0 for intersection_id in INTERSECTION_IDS}
        self.intersection_lanes: dict[str, dict[Phase, tuple[str, ...]]] = {}
        self.downstream_lanes: dict[str, dict[Phase, tuple[str, ...]]] = {}
        self.left_turn_lanes: dict[str, dict[Phase, tuple[str, ...]]] = {}
        self.decision_traces: list[dict[str, object]] = []

    def _incident_active(self) -> bool:
        return (
            self.scenario.incident_start is not None
            and self.scenario.incident_end is not None
            and self.scenario.incident_start <= self.step_number < self.scenario.incident_end
        )

    def _add_arrivals(self) -> None:
        for route_id, direction in ROUTE_DIRECTIONS.items():
            probability = self.scenario.arrival_probability(
                route_id, direction, self.step_number
            )
            if self.random.random() >= probability:
                continue
            vehicle_id = f"{route_id}_{self.seed}_{self.vehicle_counter}"
            self.vehicle_counter += 1
            self.traci.vehicle.add(
                vehID=vehicle_id,
                routeID=route_id,
                typeID=self.scenario.vehicle_type,
                depart="now",
                departLane="best",
            )

    def _queue(self, lane_ids: tuple[str, ...]) -> int:
        return sum(self.traci.lane.getLastStepHaltingNumber(lane_id) for lane_id in lane_ids)

    def _downstream_ratio(self, lane_ids: tuple[str, ...]) -> float:
        if not lane_ids:
            return 0.0
        mean_occupancy_percent = sum(
            self.traci.lane.getLastStepOccupancy(lane_id) for lane_id in lane_ids
        ) / len(lane_ids)
        # A lane does not need to reach 100% detector occupancy to be effectively full.
        # Treat 35% mean occupancy as the practical saturation point for this grid.
        return min(1.0, mean_occupancy_percent / 35.0)

    def observe(self) -> NetworkState:
        intersections: dict[str, IntersectionState] = {}
        for intersection_id, directions in self.intersection_lanes.items():
            pending = self.pending_green.get(intersection_id)
            if pending is None:
                current_index = self.traci.trafficlight.getPhase(intersection_id)
                current_phase = phase_from_sumo_index(current_index)
            elif pending.stage in {"yellow", "all_red"}:
                current_phase = pending.source
            else:
                current_phase = pending.target
            incident_direction = None
            if self._incident_active() and intersection_id == self.scenario.incident_intersection:
                incident_direction = self.scenario.incident_direction
            intersections[intersection_id] = IntersectionState(
                intersection_id=intersection_id,
                ns_queue=self._queue(directions[Phase.NS]),
                ew_queue=self._queue(directions[Phase.EW]),
                phase=current_phase,
                ns_downstream_ratio=self._downstream_ratio(
                    self.downstream_lanes[intersection_id][Phase.NS]
                ),
                ew_downstream_ratio=self._downstream_ratio(
                    self.downstream_lanes[intersection_id][Phase.EW]
                ),
                incident_direction=incident_direction,
            )
        return NetworkState(step=self.step_number, intersections=intersections)

    def _update_incident(self) -> None:
        lane_id = self.scenario.incident_lane
        if lane_id is None:
            return
        speed = self.config.incident_speed if self._incident_active() else 13.89
        self.traci.lane.setMaxSpeed(lane_id, speed)

    def _axis_for_lane(self, lane_id: str) -> Phase:
        shape = self.traci.lane.getShape(lane_id)
        if len(shape) < 2:
            raise ValueError(f"lane {lane_id} has no usable shape")
        start, end = shape[0], shape[-1]
        return Phase.EW if abs(end[0] - start[0]) >= abs(end[1] - start[1]) else Phase.NS

    def _is_left_turn(self, incoming_lane: str, outgoing_lane: str) -> bool:
        incoming_shape = self.traci.lane.getShape(incoming_lane)
        outgoing_shape = self.traci.lane.getShape(outgoing_lane)
        if len(incoming_shape) < 2 or len(outgoing_shape) < 2:
            return False
        in_start, in_end = incoming_shape[-2], incoming_shape[-1]
        out_start, out_end = outgoing_shape[0], outgoing_shape[1]
        in_dx, in_dy = in_end[0] - in_start[0], in_end[1] - in_start[1]
        out_dx, out_dy = out_end[0] - out_start[0], out_end[1] - out_start[1]
        return in_dx * out_dy - in_dy * out_dx > 0.5

    def _prepare_runtime_network(self) -> None:
        for route_id, (from_edge, to_edge) in ROUTE_ENDPOINTS.items():
            route = self.traci.simulation.findRoute(from_edge, to_edge)
            if not route.edges:
                raise ValueError(f"SUMO could not build route {route_id}")
            self.traci.route.add(route_id, route.edges)

        for intersection_id in INTERSECTION_IDS:
            grouped = {Phase.NS: set(), Phase.EW: set()}
            downstream = {Phase.NS: set(), Phase.EW: set()}
            left_turns = {Phase.NS: set(), Phase.EW: set()}
            for lane_id in self.traci.trafficlight.getControlledLanes(intersection_id):
                grouped[self._axis_for_lane(lane_id)].add(lane_id)
            for controlled_group in self.traci.trafficlight.getControlledLinks(intersection_id):
                for incoming_lane, outgoing_lane, _via_lane in controlled_group:
                    axis = self._axis_for_lane(incoming_lane)
                    downstream[self._axis_for_lane(outgoing_lane)].add(outgoing_lane)
                    if self._is_left_turn(incoming_lane, outgoing_lane):
                        left_turns[axis].add(incoming_lane)
            self.intersection_lanes[intersection_id] = {
                axis: tuple(sorted(lanes)) for axis, lanes in grouped.items()
            }
            self.downstream_lanes[intersection_id] = {
                axis: tuple(sorted(lanes)) for axis, lanes in downstream.items()
            }
            self.left_turn_lanes[intersection_id] = {
                axis: tuple(sorted(lanes)) for axis, lanes in left_turns.items()
            }

    def _set_all_red(self, intersection_id: str) -> None:
        state_length = len(self.traci.trafficlight.getRedYellowGreenState(intersection_id))
        self.traci.trafficlight.setRedYellowGreenState(intersection_id, "r" * state_length)

    def _set_program_phase(self, intersection_id: str, phase_index: int, duration: int) -> None:
        self.traci.trafficlight.setProgram(intersection_id, "0")
        self.traci.trafficlight.setPhase(intersection_id, phase_index)
        self.traci.trafficlight.setPhaseDuration(intersection_id, duration)

    def _left_turn_queue(self, intersection_id: str, direction: Phase) -> int:
        return self._queue(self.left_turn_lanes[intersection_id][direction])

    def _finish_yellow_phases(self) -> None:
        for intersection_id, transition in list(self.pending_green.items()):
            if self.step_number < transition.end_step:
                continue
            if transition.stage == "yellow":
                self._set_all_red(intersection_id)
                self.pending_green[intersection_id] = PendingTransition(
                    transition.source,
                    transition.target,
                    "all_red",
                    self.step_number + self.config.all_red_time,
                )
            elif transition.stage == "all_red":
                left_queue = self._left_turn_queue(intersection_id, transition.target)
                if left_queue >= self.config.protected_left_queue_threshold:
                    self._set_program_phase(
                        intersection_id,
                        protected_left_phase_index(transition.target),
                        self.config.protected_left_time,
                    )
                    self.pending_green[intersection_id] = PendingTransition(
                        transition.source,
                        transition.target,
                        "left_green",
                        self.step_number + self.config.protected_left_time,
                    )
                else:
                    self._set_program_phase(
                        intersection_id, green_phase_index(transition.target), 1_000_000
                    )
                    self.green_since[intersection_id] = self.step_number
                    del self.pending_green[intersection_id]
            elif transition.stage == "left_green":
                self._set_program_phase(
                    intersection_id,
                    protected_left_yellow_index(transition.target),
                    self.config.yellow_time,
                )
                self.pending_green[intersection_id] = PendingTransition(
                    transition.source,
                    transition.target,
                    "left_yellow",
                    self.step_number + self.config.yellow_time,
                )
            elif transition.stage == "left_yellow":
                self._set_all_red(intersection_id)
                self.pending_green[intersection_id] = PendingTransition(
                    transition.source,
                    transition.target,
                    "left_all_red",
                    self.step_number + self.config.all_red_time,
                )
            elif transition.stage == "left_all_red":
                self._set_program_phase(
                    intersection_id, green_phase_index(transition.target), 1_000_000
                )
                self.green_since[intersection_id] = self.step_number
                del self.pending_green[intersection_id]

    def _apply_actions(self, state: NetworkState, controller: Controller, metrics: RunMetrics) -> None:
        if self.step_number % self.config.decision_interval != 0:
            return
        actions, trace = controller.decide_with_trace(state)
        if set(actions) != set(INTERSECTION_IDS):
            raise ValueError("controller must return one action for every SUMO intersection")
        execution: list[dict[str, object]] = []
        for intersection_id, action in actions.items():
            if intersection_id in self.pending_green:
                execution.append(
                    {
                        "intersection": intersection_id,
                        "result": "pending_transition",
                        "applied": False,
                    }
                )
                continue
            current = state.intersections[intersection_id].phase
            green_duration = self.step_number - self.green_since[intersection_id]
            if action.phase == current:
                execution.append(
                    {
                        "intersection": intersection_id,
                        "result": "kept_current_phase",
                        "applied": True,
                    }
                )
                continue
            if green_duration < self.config.min_green:
                execution.append(
                    {
                        "intersection": intersection_id,
                        "result": "blocked_by_minimum_green",
                        "applied": False,
                    }
                )
                continue
            self.traci.trafficlight.setPhase(intersection_id, yellow_phase_index(current))
            self.traci.trafficlight.setPhaseDuration(
                intersection_id, self.config.yellow_time
            )
            self.pending_green[intersection_id] = PendingTransition(
                current,
                action.phase,
                "yellow",
                self.step_number + self.config.yellow_time,
            )
            metrics.phase_switches += 1
            execution.append(
                {
                    "intersection": intersection_id,
                    "result": "started_safe_transition",
                    "applied": True,
                }
            )
        trace["execution"] = execution
        self.decision_traces.append(trace)
        self.decision_traces = self.decision_traces[-12:]

    def run(self, controller: Controller) -> RunMetrics:
        metrics = RunMetrics(
            controller=controller.name,
            scenario=self.scenario.name,
            seed=self.seed,
        )
        command = [
            str(self.sumo_binary),
            "-c",
            str(self.config_path),
            "--seed",
            str(self.seed),
            "--no-step-log",
            "true",
            "--no-warnings",
            "true",
        ]
        if self.sumo_binary.stem.lower() == "sumo-gui":
            command.append("--start")
        self.traci.start(command)
        try:
            self._prepare_runtime_network()
            for intersection_id in INTERSECTION_IDS:
                self._set_all_red(intersection_id)
            for _ in range(self.config.startup_all_red_time):
                self.traci.simulationStep()
            for intersection_id in INTERSECTION_IDS:
                self._set_program_phase(intersection_id, 0, 1_000_000)

            for step in range(self.config.steps):
                self.step_number = step
                self._add_arrivals()
                self._update_incident()
                self.traci.simulationStep()
                metrics.arrived += self.traci.simulation.getDepartedNumber()
                metrics.departed += self.traci.simulation.getArrivedNumber()
                self._finish_yellow_phases()
                state = self.observe()
                local_queues = [local.total_queue for local in state.intersections.values()]
                metrics.total_wait += sum(local_queues)
                metrics.max_queue = max(metrics.max_queue, *local_queues)
                self._apply_actions(state, controller, metrics)
                if self.on_step is not None:
                    self.on_step(self.traci, self.step_number)
                metrics.steps += 1
        finally:
            self.traci.close(wait=self.sumo_binary.stem.lower() != "sumo-gui")
        return metrics
