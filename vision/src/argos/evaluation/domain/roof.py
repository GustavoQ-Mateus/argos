from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from argos.evaluation.domain.ground_truth import OrientedBox, Vector

ROOF_CLEARANCE_METERS = 0.02


@dataclass(frozen=True, slots=True)
class PropBox:
    extent: Vector
    center: Vector


@dataclass(frozen=True, slots=True)
class RoofLoad:
    attach: Vector
    size: Vector


def roof_load(prop: PropBox, rotation: Sequence[Sequence[float]]) -> RoofLoad:
    matrix = np.asarray(rotation, dtype=np.float64)
    half = np.abs(matrix) @ np.asarray(prop.extent)
    center = matrix @ np.asarray(prop.center)
    attach = (float(-center[0]), float(-center[1]), float(ROOF_CLEARANCE_METERS + half[2] - center[2]))
    return RoofLoad(attach, (float(2.0 * half[0]), float(2.0 * half[1]), float(2.0 * half[2])))


def box_on_roof(body: OrientedBox, size: Vector) -> OrientedBox:
    axes = np.asarray(body.half_axes, dtype=np.float64)
    units = axes / np.linalg.norm(axes, axis=1)[:, None]
    center = np.asarray(body.center) + axes[2] + units[2] * (ROOF_CLEARANCE_METERS + size[2] / 2.0)
    half = units * (np.asarray(size) / 2.0)[:, None]
    return OrientedBox(
        (float(center[0]), float(center[1]), float(center[2])),
        (
            (float(half[0][0]), float(half[0][1]), float(half[0][2])),
            (float(half[1][0]), float(half[1][1]), float(half[1][2])),
            (float(half[2][0]), float(half[2][1]), float(half[2][2])),
        ),
    )
