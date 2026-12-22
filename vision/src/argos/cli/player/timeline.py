import math
from collections.abc import Sequence

from argos.cli.player.style import COLUMNS_PER_SECOND
from argos.vision import TrackedBox

SECONDS_PER_MINUTE = 60


def box_for_frame(boxes: Sequence[TrackedBox], frame_index: int) -> TrackedBox | None:
    earlier = [box for box in boxes if box.frame_index <= frame_index]
    if not earlier or frame_index > max(box.frame_index for box in boxes):
        return None
    return max(earlier, key=lambda box: box.frame_index)


def track_by_frame(boxes: Sequence[TrackedBox]) -> dict[int, TrackedBox]:
    ordered = sorted(boxes, key=lambda box: box.frame_index)
    track: dict[int, TrackedBox] = {}
    if not ordered:
        return track
    for current, following in zip(ordered, [*ordered[1:], None], strict=True):
        last = following.frame_index - 1 if following is not None else current.frame_index
        for index in range(current.frame_index, max(last, current.frame_index) + 1):
            track[index] = current
    return track


def clock(seconds: float) -> str:
    whole = max(0, int(seconds))
    return f"{whole // SECONDS_PER_MINUTE:02d}:{whole % SECONDS_PER_MINUTE:02d}"


def activity_columns(
    passages: Sequence[tuple[float, float]], suspect: tuple[float, float], duration: float
) -> tuple[tuple[int, bool], ...]:
    columns: list[tuple[int, bool]] = []
    for index in range(max(1, math.ceil(duration * COLUMNS_PER_SECOND))):
        start, end = index / COLUMNS_PER_SECOND, (index + 1) / COLUMNS_PER_SECOND
        count = sum(1 for first, last in passages if first < end and last > start)
        columns.append((count, suspect[0] < end and suspect[1] > start))
    return tuple(columns)
