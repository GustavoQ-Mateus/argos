from collections.abc import Sequence

from argos.cli.player.geometry import Rectangle
from argos.cli.player.style import (
    LABEL_BELOW_GAP,
    LABEL_GAP,
    LABEL_MINIMUM_WIDTH,
    SUSPECT_AREA_ABOVE,
    SUSPECT_AREA_BELOW,
    SUSPECT_AREA_SIDE,
)
from argos.vision import BoundingBox

Area = tuple[float, float, float, float]


def overlaps(first: Area, second: Area) -> bool:
    return first[0] < second[2] and first[2] > second[0] and first[1] < second[3] and first[3] > second[1]


def suspect_area(box: BoundingBox, scale: float) -> Area:
    side = SUSPECT_AREA_SIDE * scale
    top = box.top - box.height * SUSPECT_AREA_ABOVE
    return (
        box.left - side,
        top,
        box.left + box.width + side,
        top + box.height * (1 + SUSPECT_AREA_ABOVE) + SUSPECT_AREA_BELOW * scale,
    )


def candidates(box: BoundingBox, size: tuple[int, int], video: Rectangle, scale: float) -> list[tuple[int, int]]:
    width, height = size
    gap = max(1, round(LABEL_GAP * scale))
    left = round(box.left) - 1
    right = round(box.left + box.width) - width + 1
    above = round(box.top) - height - gap
    top = above if above >= video.top else round(box.top) + gap
    bottom = min(round(box.top + box.height) + gap, video.bottom - height - 1)

    def clamped(x: int) -> int:
        return max(video.left, min(x, video.right - width))

    return [(clamped(left), top), (clamped(right), top), (clamped(left), bottom), (clamped(right), bottom)]


def place_label(
    box: BoundingBox,
    size: tuple[int, int],
    video: Rectangle,
    scale: float,
    blocked: Sequence[Area],
) -> tuple[int, int] | None:
    if box.width < LABEL_MINIMUM_WIDTH * scale:
        return None
    for left, top in candidates(box, size, video, scale):
        area = (left, top, left + size[0], top + size[1])
        if not any(overlaps(area, other) for other in blocked):
            return left, top
    return None


def suspect_label_origin(box: BoundingBox, size: tuple[int, int], video: Rectangle, scale: float) -> tuple[int, int]:
    width, height = size
    left = max(video.left, min(round(box.left) - 1, video.right - width))
    top = min(round(box.top + box.height) + max(1, round(LABEL_BELOW_GAP * scale)), video.bottom - height - 1)
    return left, top
