import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from argos.vision import BoundingBox

VEHICLE_TAGS = (14, 15, 16, 17, 18, 19)
MEMBERSHIP_MARGIN_METERS = 0.25
CARGO_MARGIN_METERS = 0.05
OCCLUSION_TOLERANCE_METERS = 0.3
MINIMUM_OWNED_SHARE = 0.5
NEAR_PLANE_METERS = 0.1

Vector = tuple[float, float, float]
Points = npt.NDArray[np.float64]
Mask = npt.NDArray[np.bool_]
Indexes = npt.NDArray[np.intp]


@dataclass(frozen=True, slots=True)
class CameraModel:
    width: int
    height: int
    field_of_view_degrees: float

    @property
    def focal_length(self) -> float:
        return self.width / (2.0 * math.tan(math.radians(self.field_of_view_degrees) / 2.0))

    def rays(self, rows: Indexes, columns: Indexes) -> Points:
        right = (columns + 0.5 - self.width / 2.0) / self.focal_length
        up = (self.height / 2.0 - rows - 0.5) / self.focal_length
        return np.stack([np.ones_like(right), right, up], axis=1).astype(np.float64)


@dataclass(frozen=True, slots=True)
class OrientedBox:
    center: Vector
    half_axes: tuple[Vector, Vector, Vector]

    def corners(self) -> Points:
        signs = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], dtype=np.float64)
        return np.asarray(self.center) + signs @ np.asarray(self.half_axes)

    def contains(self, points: Points, margin: float) -> Mask:
        units, halves = self._frame()
        return np.all(np.abs((points - np.asarray(self.center)) @ units.T) <= halves + margin, axis=1)

    def entry_depths(self, rays: Points) -> Points:
        units, halves = self._frame()
        origin = -(np.asarray(self.center) @ units.T)
        directions = rays @ units.T
        directions = np.where(np.abs(directions) < 1e-9, 1e-9, directions)
        first = (-halves - origin) / directions
        second = (halves - origin) / directions
        entry = np.max(np.minimum(first, second), axis=1)
        leave = np.min(np.maximum(first, second), axis=1)
        return np.where((leave >= entry) & (leave > 0.0), np.maximum(entry, 0.0), np.inf)

    def _frame(self) -> tuple[Points, Points]:
        axes = np.asarray(self.half_axes, dtype=np.float64)
        halves = np.linalg.norm(axes, axis=1)
        return axes / halves[:, None], halves


@dataclass(frozen=True, slots=True)
class VehicleSolid:
    identity: str
    body: OrientedBox
    cargo: OrientedBox | None


@dataclass(frozen=True)
class SensorFrame:
    tags: npt.NDArray[np.uint8]
    instances: npt.NDArray[np.uint32]
    depth: npt.NDArray[np.float32]


@dataclass(frozen=True, slots=True)
class VehicleAnnotation:
    identity: str
    box: BoundingBox
    visible_pixels: int
    visible_share: float
    cargo_pixels: int
    share_counting_only_vehicles: float


@dataclass(frozen=True, slots=True)
class UnclaimedRegion:
    box: BoundingBox
    pixels: int


@dataclass(frozen=True, slots=True)
class Observation:
    annotations: list[VehicleAnnotation]
    unclaimed: list[UnclaimedRegion]

    @property
    def unclaimed_pixels(self) -> int:
        return max((region.pixels for region in self.unclaimed), default=0)


def projected_pixels(box: OrientedBox, camera: CameraModel) -> tuple[Indexes, Indexes]:
    corners = box.corners()
    forward = corners[:, 0]
    nothing = np.empty(0, dtype=np.intp)
    if np.all(forward <= NEAR_PLANE_METERS):
        return nothing, nothing
    left, top, right, bottom = 0, 0, camera.width, camera.height
    if np.all(forward > NEAR_PLANE_METERS):
        columns = camera.width / 2.0 + camera.focal_length * corners[:, 1] / forward
        rows = camera.height / 2.0 - camera.focal_length * corners[:, 2] / forward
        left, right = max(0, math.floor(columns.min())), min(camera.width, math.ceil(columns.max()))
        top, bottom = max(0, math.floor(rows.min())), min(camera.height, math.ceil(rows.max()))
    if left >= right or top >= bottom:
        return nothing, nothing
    grid_rows, grid_columns = np.mgrid[top:bottom, left:right]
    return grid_rows.ravel(), grid_columns.ravel()


def world_points(frame: SensorFrame, camera: CameraModel, rows: Indexes, columns: Indexes) -> Points:
    return camera.rays(rows, columns) * frame.depth[rows, columns][:, None]


def owners(frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid]) -> npt.NDArray[np.int32]:
    labels = np.full(frame.tags.shape, -1, dtype=np.int32)
    rows, columns = np.nonzero(np.isin(frame.tags, VEHICLE_TAGS))
    if not len(rows) or not vehicles:
        return labels
    points = world_points(frame, camera, rows, columns)
    _, groups = np.unique(frame.instances[rows, columns], return_inverse=True)
    sizes = np.bincount(groups)
    inside = np.stack(
        [
            np.bincount(groups, weights=vehicle.body.contains(points, MEMBERSHIP_MARGIN_METERS), minlength=len(sizes))
            for vehicle in vehicles
        ]
    )
    best = np.argmax(inside, axis=0)
    owned = inside[best, np.arange(len(sizes))] >= MINIMUM_OWNED_SHARE * sizes
    labels[rows, columns] = np.where(owned, best, -1)[groups]
    return labels


def cargo_mask(frame: SensorFrame, camera: CameraModel, cargo: OrientedBox | None) -> Mask:
    mask = np.zeros(frame.tags.shape, dtype=np.bool_)
    if cargo is None:
        return mask
    rows, columns = projected_pixels(cargo, camera)
    inside = cargo.contains(world_points(frame, camera, rows, columns), CARGO_MARGIN_METERS)
    mask[rows[inside], columns[inside]] = True
    return mask


def hidden_pixels(frame: SensorFrame, camera: CameraModel, body: OrientedBox, own: Mask) -> Mask:
    mask = np.zeros(frame.tags.shape, dtype=np.bool_)
    rows, columns = projected_pixels(body, camera)
    entry = body.entry_depths(camera.rays(rows, columns))
    in_front = np.isfinite(entry) & (frame.depth[rows, columns] < entry - OCCLUSION_TOLERANCE_METERS)
    mask[rows[in_front], columns[in_front]] = True
    return mask & ~own


def unclaimed_vehicles(frame: SensorFrame, labels: npt.NDArray[np.int32], minimum_width: int) -> list[UnclaimedRegion]:
    rows, columns = np.nonzero(np.isin(frame.tags, VEHICLE_TAGS) & (labels < 0))
    if not len(rows):
        return []
    identifiers, groups = np.unique(frame.instances[rows, columns], return_inverse=True)
    regions: list[UnclaimedRegion] = []
    for group in range(len(identifiers)):
        of_group = groups == group
        left, right = int(columns[of_group].min()), int(columns[of_group].max())
        if right - left + 1 < minimum_width:
            continue
        top, bottom = int(rows[of_group].min()), int(rows[of_group].max())
        box = BoundingBox(left, top, right - left + 1, bottom - top + 1)
        regions.append(UnclaimedRegion(box, int(np.count_nonzero(of_group))))
    return regions


def annotations_of(
    frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid], labels: npt.NDArray[np.int32]
) -> list[VehicleAnnotation]:
    cargos = [cargo_mask(frame, camera, vehicle.cargo) for vehicle in vehicles]
    vehicle_pixels = np.isin(frame.tags, VEHICLE_TAGS)
    annotations: list[VehicleAnnotation] = []
    for index, vehicle in enumerate(vehicles):
        visible = labels == index
        count = int(np.count_nonzero(visible))
        if not count:
            continue
        hidden = hidden_pixels(frame, camera, vehicle.body, visible | cargos[index])
        of_vehicles = vehicle_pixels.copy()
        for other, cargo in enumerate(cargos):
            if other != index:
                of_vehicles |= cargo
        hidden_count = int(np.count_nonzero(hidden))
        hidden_by_vehicles = int(np.count_nonzero(hidden & of_vehicles))
        rows, columns = np.nonzero(visible)
        box = BoundingBox(
            int(columns.min()),
            int(rows.min()),
            int(columns.max() - columns.min() + 1),
            int(rows.max() - rows.min() + 1),
        )
        annotations.append(
            VehicleAnnotation(
                vehicle.identity,
                box,
                count,
                count / (count + hidden_count),
                int(np.count_nonzero(cargos[index])),
                count / (count + hidden_by_vehicles),
            )
        )
    return annotations


def annotate(frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid]) -> list[VehicleAnnotation]:
    return annotations_of(frame, camera, vehicles, owners(frame, camera, vehicles))


def observe(
    frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid], minimum_width: int
) -> Observation:
    labels = owners(frame, camera, vehicles)
    return Observation(
        annotations_of(frame, camera, vehicles, labels),
        unclaimed_vehicles(frame, labels, minimum_width),
    )
