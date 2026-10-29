from __future__ import annotations

from dataclasses import dataclass

from .models import Phase


@dataclass(frozen=True)
class Scenario:
    name: str
    ns_arrival_rate: float
    ew_arrival_rate: float
    incident_intersection: str | None = None
    incident_direction: Phase | None = None
    incident_start: int = 45
    incident_end: int = 105
    emergency_intersection: str | None = None
    emergency_direction: Phase | None = None
    emergency_start: int = 70
    emergency_end: int = 82

    def incident_at(self, step: int, intersection_id: str) -> Phase | None:
        if (
            self.incident_intersection == intersection_id
            and self.incident_start <= step < self.incident_end
        ):
            return self.incident_direction
        return None

    def emergency_at(self, step: int, intersection_id: str) -> Phase | None:
        if (
            self.emergency_intersection == intersection_id
            and self.emergency_start <= step < self.emergency_end
        ):
            return self.emergency_direction
        return None


SCENARIOS: dict[str, Scenario] = {
    "normal": Scenario(
        name="normal",
        ns_arrival_rate=0.72,
        ew_arrival_rate=0.68,
    ),
    "peak": Scenario(
        name="peak",
        ns_arrival_rate=1.18,
        ew_arrival_rate=1.05,
    ),
    "incident": Scenario(
        name="incident",
        ns_arrival_rate=0.92,
        ew_arrival_rate=0.88,
        incident_intersection="B",
        incident_direction=Phase.EW,
        emergency_intersection="A",
        emergency_direction=Phase.NS,
    ),
}

