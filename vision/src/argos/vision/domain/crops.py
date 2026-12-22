from dataclasses import dataclass, field

import numpy as np

from argos.vision.domain.features import BoundingBox, NotObservedReason
from argos.vision.domain.limits import MAX_CROPS_PER_PASSAGE, Limits
from argos.vision.domain.video import Frame

LUMA_WEIGHTS = np.array([0.299, 0.587, 0.114])
LAPLACIAN_MIN_SIDE = 3


@dataclass(frozen=True, slots=True, eq=False)
class Crop:
    pixels: Frame
    frame_index: int
    time_seconds: float
    sharpness: float


@dataclass(slots=True)
class CropSelector:
    limits: Limits
    _kept: list[Crop] = field(default_factory=list[Crop])
    _saw_box_inside: bool = False

    def consider(self, frame: Frame, box: BoundingBox, frame_index: int, time_seconds: float) -> None:
        if not self._is_inside(frame, box):
            return
        self._saw_box_inside = True
        if box.width < self.limits.min_crop_width_pixels:
            return
        pixels = cut(frame, box)
        self._offer(Crop(pixels, frame_index, time_seconds, laplacian_variance(pixels)))

    def crops(self) -> tuple[Crop, ...]:
        return tuple(sorted(self._kept, key=lambda crop: crop.time_seconds))

    def missing_reason(self) -> NotObservedReason | None:
        if self._kept:
            return None
        return NotObservedReason.SMALL_IMAGE if self._saw_box_inside else NotObservedReason.PART_OUT_OF_VIEW

    def _is_inside(self, frame: Frame, box: BoundingBox) -> bool:
        margin = self.limits.border_margin_pixels
        height, width = frame.shape[:2]
        return (
            box.left >= margin
            and box.top >= margin
            and box.left + box.width <= width - margin
            and box.top + box.height <= height - margin
        )

    def _offer(self, crop: Crop) -> None:
        interval = self.limits.min_crop_interval_seconds
        neighbours = [kept for kept in self._kept if abs(kept.time_seconds - crop.time_seconds) < interval]
        if neighbours:
            if crop.sharpness > max(neighbour.sharpness for neighbour in neighbours):
                self._kept = [kept for kept in self._kept if kept not in neighbours]
                self._kept.append(crop)
            return
        if len(self._kept) < MAX_CROPS_PER_PASSAGE:
            self._kept.append(crop)
            return
        sharpest_last = min(self._kept, key=lambda kept: kept.sharpness)
        if crop.sharpness > sharpest_last.sharpness:
            self._kept.remove(sharpest_last)
            self._kept.append(crop)


def cut(frame: Frame, box: BoundingBox) -> Frame:
    height, width = frame.shape[:2]
    left, top = max(0, int(box.left)), max(0, int(box.top))
    right, bottom = min(width, int(np.ceil(box.left + box.width))), min(height, int(np.ceil(box.top + box.height)))
    return frame[top:bottom, left:right].copy()


def laplacian_variance(pixels: Frame) -> float:
    height, width = pixels.shape[:2]
    if height < LAPLACIAN_MIN_SIDE or width < LAPLACIAN_MIN_SIDE:
        return 0.0
    gray = pixels @ LUMA_WEIGHTS
    response = gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:] - 4.0 * gray[1:-1, 1:-1]
    return float(response.var())
