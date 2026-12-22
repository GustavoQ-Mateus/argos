from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from argos.evaluation.domain.validation.box import Box

Matrix = NDArray[np.float64]
CORNER_COLUMNS = 4


def corners_of(boxes: Sequence[Box]) -> Matrix:
    if not boxes:
        return np.zeros((0, CORNER_COLUMNS), dtype=np.float64)
    return np.asarray(
        [(box.left, box.top, box.left + box.width, box.top + box.height) for box in boxes], dtype=np.float64
    )


def overlap_matrix(firsts: Sequence[Box], seconds: Sequence[Box]) -> Matrix:
    first, second = corners_of(firsts), corners_of(seconds)
    width = np.minimum(first[:, None, 2], second[None, :, 2]) - np.maximum(first[:, None, 0], second[None, :, 0])
    height = np.minimum(first[:, None, 3], second[None, :, 3]) - np.maximum(first[:, None, 1], second[None, :, 1])
    intersection = np.clip(width, 0.0, None) * np.clip(height, 0.0, None)
    first_area = (first[:, 2] - first[:, 0]) * (first[:, 3] - first[:, 1])
    second_area = (second[:, 2] - second[:, 0]) * (second[:, 3] - second[:, 1])
    union = first_area[:, None] + second_area[None, :] - intersection
    return np.divide(intersection, union, out=np.zeros_like(intersection), where=union > 0.0)


def intersection_over_union(first: Box, second: Box) -> float:
    return float(overlap_matrix([first], [second])[0, 0])
