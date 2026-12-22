from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray

from argos.vision import BoundingBox, TrackedBox
from argos.vision.domain.video import Frame

MARGIN = 0.04
VERTICAL_ANCHOR = 0.4
EDGE_MARGIN = 0.02


@dataclass(frozen=True, slots=True)
class Photo:
    width: int
    height: int
    ppm: bytes


def is_whole(box: BoundingBox, frame: tuple[int, int]) -> bool:
    margin_x, margin_y = frame[0] * EDGE_MARGIN, frame[1] * EDGE_MARGIN
    return (
        box.left > margin_x
        and box.top > margin_y
        and box.left + box.width < frame[0] - margin_x
        and box.top + box.height < frame[1] - margin_y
    )


def best_box(boxes: Sequence[TrackedBox], frame: tuple[int, int]) -> TrackedBox | None:
    if not boxes:
        return None
    pool = [tracked for tracked in boxes if is_whole(tracked.box, frame)] or list(boxes)
    return max(pool, key=lambda tracked: tracked.box.width * tracked.box.height)


def frame_at(frames: Iterator[Frame], index: int) -> Frame | None:
    try:
        for position, frame in enumerate(frames):
            if position == index:
                return frame
    finally:
        close = getattr(frames, "close", None)
        if close is not None:
            close()
    return None


def source_rectangle(box: BoundingBox, frame: tuple[int, int], size: tuple[int, int]) -> tuple[int, int, int, int]:
    margin_x, margin_y = box.width * MARGIN, box.height * MARGIN
    left = max(0.0, box.left - margin_x)
    top = max(0.0, box.top - margin_y)
    right = min(float(frame[0]), box.left + box.width + margin_x)
    bottom = min(float(frame[1]), box.top + box.height + margin_y)
    width, height = right - left, bottom - top
    wanted = size[0] / size[1]
    if width / height > wanted:
        cropped = height * wanted
        left += (width - cropped) / 2
        width = cropped
    else:
        cropped = width / wanted
        top += (height - cropped) * VERTICAL_ANCHOR
        height = cropped
    return round(left), round(top), max(1, round(width)), max(1, round(height))


def interpolate(source: NDArray[np.float64], count: int, axis: int) -> NDArray[np.float64]:
    length = source.shape[axis]
    positions = cast("NDArray[np.float64]", np.linspace(0, length - 1, count))
    low = np.floor(positions).astype(np.intp)
    high = np.minimum(low + 1, length - 1)
    weight = positions - low
    shape = [1, 1, 1]
    shape[axis] = count
    shaped = weight.reshape(shape)
    first = np.take(source, low, axis=axis)
    second = np.take(source, high, axis=axis)
    return first * (1 - shaped) + second * shaped


def resize(image: Frame, width: int, height: int) -> Frame:
    source = image.astype(np.float64)
    blended = interpolate(interpolate(source, height, 0), width, 1)
    return np.clip(np.rint(blended), 0, 255).astype(np.uint8)


def make_photo(frame: Frame, box: BoundingBox, size: tuple[int, int]) -> Photo:
    frame_size = (frame.shape[1], frame.shape[0])
    left, top, width, height = source_rectangle(box, frame_size, size)
    cropped = frame[top : top + height, left : left + width]
    resized = resize(cropped, size[0], size[1])
    return Photo(size[0], size[1], f"P6 {size[0]} {size[1]} 255\n".encode("ascii") + resized.tobytes())
