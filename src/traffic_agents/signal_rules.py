from __future__ import annotations

import math


MIN_ALL_RED_SECONDS = 1
STARTUP_ALL_RED_SECONDS = 3
MIN_CYCLE_SECONDS = 30
MAX_CYCLE_SECONDS = 200


def yellow_seconds_for_speed(speed_kmh: float) -> int:
    """Taiwan signal timing table: <=50, 51-60, and >=61 km/h."""

    if speed_kmh <= 50:
        return 3
    if speed_kmh <= 60:
        return 4
    return 5


def pedestrian_clearance_seconds(
    crossing_width_m: float,
    walking_speed_mps: float = 1.0,
) -> int:
    if crossing_width_m <= 0:
        raise ValueError("crossing width must be positive")
    if walking_speed_mps <= 0:
        raise ValueError("walking speed must be positive")
    return math.ceil(crossing_width_m / walking_speed_mps)


def cycle_length_is_valid(cycle_seconds: int) -> bool:
    return MIN_CYCLE_SECONDS <= cycle_seconds <= MAX_CYCLE_SECONDS


def protected_left_turn_is_safe(opposing_through_green: bool) -> bool:
    """A protected left arrow cannot conflict with opposing through green."""

    return not opposing_through_green
