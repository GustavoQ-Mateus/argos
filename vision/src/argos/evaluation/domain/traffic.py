import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from argos.evaluation.domain.ground_truth import Vector

STOPPED_SECONDS = 5.0
STOPPED_DISTANCE_METERS = 1.0


@dataclass(frozen=True, slots=True)
class TrafficFailures:
    never_placed: tuple[str, ...] = ()
    stopped: tuple[str, ...] = ()


def stopped_vehicles(positions: Sequence[Mapping[str, Vector]], frames_per_second: int) -> tuple[str, ...]:
    window = round(STOPPED_SECONDS * frames_per_second)
    tracks: dict[str, list[Vector]] = {}
    for frame in positions:
        for identity, position in frame.items():
            tracks.setdefault(identity, []).append(position)
    return tuple(
        identity
        for identity, track in tracks.items()
        if any(
            math.dist(before, after) < STOPPED_DISTANCE_METERS
            for before, after in zip(track, track[window:], strict=False)
        )
    )
