from collections.abc import Sequence

from argos.vision import BoundingBox

PROTECTED_ABOVE_FRACTION = 0.25

Rectangle = tuple[float, float, float, float]


def panel_origin(
    boxes: Sequence[BoundingBox], panel: tuple[int, int], window: tuple[int, int], gap: int, bottom_limit: int
) -> tuple[int, int]:
    right = max(window[0] - panel[0] - gap, 0)
    bottom = max(bottom_limit - panel[1] - gap, 0)
    corners = ((right, bottom), (gap, bottom), (right, gap), (gap, gap))
    protected = [protected_area(box) for box in boxes]
    return min(corners, key=lambda corner: covered(corner, panel, protected))


def protected_area(box: BoundingBox) -> Rectangle:
    room = box.height * PROTECTED_ABOVE_FRACTION
    return box.left, box.top - room, box.left + box.width, box.top + box.height


def covered(corner: tuple[int, int], panel: tuple[int, int], areas: Sequence[Rectangle]) -> float:
    left, top = corner
    return sum(overlap((left, top, left + panel[0], top + panel[1]), area) for area in areas)


def overlap(first: Rectangle, second: Rectangle) -> float:
    width = min(first[2], second[2]) - max(first[0], second[0])
    height = min(first[3], second[3]) - max(first[1], second[1])
    return max(width, 0) * max(height, 0)
