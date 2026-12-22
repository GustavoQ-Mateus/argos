import math
from collections.abc import Sequence
from dataclasses import dataclass

Position = tuple[float, float, float]
Frame = Sequence[Position]


@dataclass(frozen=True, slots=True)
class Comparison:
    frames_compared: int
    vehicles: int
    largest_difference_meters: float
    frames_over_tolerance: int
    first_frame_over_tolerance: int | None
    same_shape: bool


def compare_runs(first: Sequence[Frame], second: Sequence[Frame], tolerance_meters: float) -> Comparison:
    frames = min(len(first), len(second))
    vehicles = min((len(frame) for frame in (*first, *second)), default=0)
    largest = 0.0
    over: list[int] = []
    for index in range(frames):
        worst = max(
            (math.dist(a, b) for a, b in zip(first[index], second[index], strict=False)),
            default=0.0,
        )
        largest = max(largest, worst)
        if worst > tolerance_meters:
            over.append(index)
    same_shape = len(first) == len(second) and all(len(a) == len(b) for a, b in zip(first, second, strict=True))
    return Comparison(frames, vehicles, largest, len(over), over[0] if over else None, same_shape)
