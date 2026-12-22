import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from argos.evaluation.domain.ground_truth import Vector

STOPPED_SECONDS = 5.0
STOPPED_DISTANCE_METERS = 1.0
QUEUE_GRACE_SECONDS = 8.0
LATE_SPAWN_LIMIT_SECONDS = 10.0


@dataclass(frozen=True, slots=True)
class TrafficFailures:
    never_placed: tuple[str, ...] = ()
    stopped: tuple[str, ...] = ()
    light: str | None = None


def free_to_move(green: Sequence[bool], frames_per_second: int) -> list[bool]:
    grace = round(QUEUE_GRACE_SECONDS * frames_per_second)
    frames_on_green = grace
    free: list[bool] = []
    for is_green in green:
        frames_on_green = frames_on_green + 1 if is_green else 0
        free.append(frames_on_green > grace)
    return free


def gives_up_on_the_entry(seconds: float, due_seconds: float, green_since_seconds: float | None) -> bool:
    if green_since_seconds is None:
        return False
    return seconds - max(due_seconds, green_since_seconds) >= LATE_SPAWN_LIMIT_SECONDS


def stopped_vehicles(
    positions: Sequence[Mapping[str, Vector]], frames_per_second: int, free: Sequence[bool] | None = None
) -> tuple[str, ...]:
    window = round(STOPPED_SECONDS * frames_per_second)
    tracks: dict[str, list[tuple[int, Vector]]] = {}
    for index, frame in enumerate(positions):
        for identity, position in frame.items():
            tracks.setdefault(identity, []).append((index, position))
    return tuple(
        identity
        for identity, track in tracks.items()
        if any(
            math.dist(before, after) < STOPPED_DISTANCE_METERS and (free is None or all(free[first : last + 1]))
            for (first, before), (last, after) in zip(track, track[window:], strict=False)
        )
    )
