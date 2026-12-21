from dataclasses import dataclass

import numpy as np

from argos.evaluation.domain.ground_truth import OrientedBox, Vector

ROOF_CLEARANCE_METERS = 0.02


@dataclass(frozen=True, slots=True)
class PropSize:
    x_meters: float
    y_meters: float
    height_meters: float


@dataclass(frozen=True, slots=True)
class RoofLoad:
    attach: Vector
    size: Vector


def roof_load(prop: PropSize, lying: bool) -> RoofLoad:
    if lying:
        attach = (-prop.height_meters / 2.0, 0.0, ROOF_CLEARANCE_METERS + prop.y_meters / 2.0)
        return RoofLoad(attach, (prop.height_meters, prop.x_meters, prop.y_meters))
    return RoofLoad((0.0, 0.0, ROOF_CLEARANCE_METERS), (prop.x_meters, prop.y_meters, prop.height_meters))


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
