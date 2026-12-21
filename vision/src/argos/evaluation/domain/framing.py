import math
from collections.abc import Sequence

import numpy as np

from argos.evaluation.domain.ground_truth import NEAR_PLANE_METERS, CameraModel, Points, Vector, VehicleSolid

FRAME_MARGIN_SHARE = 0.03
MINIMUM_UNOBSTRUCTED_SHARE = 0.95


def project(
    position: Vector, pitch_degrees: float, yaw_degrees: float, camera: CameraModel, points: Sequence[Vector]
) -> tuple[Points, Points, Points]:
    pitch, yaw = math.radians(pitch_degrees), math.radians(yaw_degrees)
    forward = (math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch))
    right = (-math.sin(yaw), math.cos(yaw), 0.0)
    up = (-math.sin(pitch) * math.cos(yaw), -math.sin(pitch) * math.sin(yaw), math.cos(pitch))
    local = (np.asarray(points, dtype=np.float64) - np.asarray(position)) @ np.asarray([forward, right, up]).T
    depth = local[:, 0]
    scale = camera.focal_length / np.where(depth > NEAR_PLANE_METERS, depth, NEAR_PLANE_METERS)
    return camera.width / 2.0 + scale * local[:, 1], camera.height / 2.0 - scale * local[:, 2], depth


def within_margins(columns: Points, rows: Points, camera: CameraModel) -> bool:
    side, edge = camera.width * FRAME_MARGIN_SHARE, camera.height * FRAME_MARGIN_SHARE
    across = columns.min() >= side and columns.max() <= camera.width - side
    return bool(across and rows.min() >= edge and rows.max() <= camera.height - edge)


def fits_the_frame(solid: VehicleSolid, camera: CameraModel) -> bool:
    boxes = [solid.body] if solid.cargo is None else [solid.body, solid.cargo]
    corners = np.concatenate([box.corners() for box in boxes])
    forward = corners[:, 0]
    if np.any(forward <= NEAR_PLANE_METERS):
        return False
    columns = camera.width / 2.0 + camera.focal_length * corners[:, 1] / forward
    rows = camera.height / 2.0 - camera.focal_length * corners[:, 2] / forward
    return within_margins(columns, rows, camera)
