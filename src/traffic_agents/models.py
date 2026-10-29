from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Phase(StrEnum):
    NS = "NS"
    EW = "EW"


@dataclass(frozen=True)
class SignalAction:
    phase: Phase
    reason: str = ""


@dataclass(frozen=True)
class IntersectionState:
    intersection_id: str
    ns_queue: int
    ew_queue: int
    phase: Phase
    ns_downstream_ratio: float
    ew_downstream_ratio: float
    incident_direction: Phase | None = None
    emergency_direction: Phase | None = None

    @property
    def total_queue(self) -> int:
        return self.ns_queue + self.ew_queue


@dataclass(frozen=True)
class NetworkState:
    step: int
    intersections: dict[str, IntersectionState]


@dataclass
class RunMetrics:
    controller: str
    scenario: str
    seed: int
    steps: int = 0
    arrived: int = 0
    departed: int = 0
    total_wait: int = 0
    max_queue: int = 0
    phase_switches: int = 0
    blocked_departures: int = 0

    @property
    def average_wait_per_step(self) -> float:
        return self.total_wait / self.steps if self.steps else 0.0

    @property
    def throughput_ratio(self) -> float:
        return self.departed / self.arrived if self.arrived else 0.0

    def as_row(self) -> dict[str, int | float | str]:
        return {
            "controller": self.controller,
            "scenario": self.scenario,
            "seed": self.seed,
            "steps": self.steps,
            "arrived": self.arrived,
            "departed": self.departed,
            "average_wait_per_step": round(self.average_wait_per_step, 3),
            "max_queue": self.max_queue,
            "throughput_ratio": round(self.throughput_ratio, 3),
            "phase_switches": self.phase_switches,
            "blocked_departures": self.blocked_departures,
        }

