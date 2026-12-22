import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from argos.vision import BoundingBox

VEHICLE_TAGS = (14, 15, 16, 17, 18, 19)
PROP_TAG = 21
MEMBERSHIP_MARGIN_METERS = 0.25
CARGO_MARGIN_METERS = 0.05
CARGO_SEARCH_MARGIN_METERS = 0.6
CARGO_SEARCH_HEIGHT_METERS = 2.0
OCCLUSION_TOLERANCE_METERS = 0.3
MINIMUM_OWNED_SHARE = 0.5
NEAR_PLANE_METERS = 0.1
TAG_VALUES = 256
NOBODY = -1

Vector = tuple[float, float, float]
Points = npt.NDArray[np.float64]
Mask = npt.NDArray[np.bool_]
Indexes = npt.NDArray[np.intp]
Pixels = tuple[Indexes, Indexes]
IS_VEHICLE_TAG: Mask = np.isin(np.arange(TAG_VALUES), VEHICLE_TAGS)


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
        return np.all(np.abs(self.local(points)) <= self.half_sizes() + margin, axis=1)

    def local(self, points: Points) -> Points:
        units, _ = self._frame()
        return (points - np.asarray(self.center)) @ units.T

    def half_sizes(self) -> Points:
        return self._frame()[1]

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
class CargoFit:
    identity: str
    pixels: int
    pixels_inside: int
    roof_gap_meters: float
    height_share: float


@dataclass(frozen=True, slots=True)
class Observation:
    annotations: list[VehicleAnnotation]
    unclaimed: list[UnclaimedRegion]
    cargo_fits: list[CargoFit] = field(default_factory=list[CargoFit])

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


def owners(
    frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid], pixels: Pixels
) -> npt.NDArray[np.int32]:
    labels = np.full(frame.tags.shape, NOBODY, dtype=np.int32)
    rows, columns = pixels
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
    labels[rows, columns] = np.where(owned, best, NOBODY)[groups]
    return labels


def cargo_pixels(frame: SensorFrame, camera: CameraModel, cargo: OrientedBox | None) -> Pixels:
    if cargo is None:
        nothing = np.empty(0, dtype=np.intp)
        return nothing, nothing
    rows, columns = projected_pixels(cargo, camera)
    inside = cargo.contains(world_points(frame, camera, rows, columns), CARGO_MARGIN_METERS)
    of_cargo = inside & ~IS_VEHICLE_TAG[frame.tags[rows, columns]]
    return rows[of_cargo], columns[of_cargo]


def cargo_fits(frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid]) -> list[CargoFit]:
    rows, columns = np.nonzero(frame.tags == PROP_TAG)
    if not len(rows):
        return []
    points = world_points(frame, camera, rows, columns)
    instances = frame.instances[rows, columns]
    fits: list[CargoFit] = []
    for vehicle in vehicles:
        if vehicle.cargo is None:
            continue
        local, halves = vehicle.body.local(points), vehicle.body.half_sizes()
        heights = local[:, 2] - halves[2]
        over_the_roof = np.all(np.abs(local[:, :2]) <= halves[:2] + CARGO_SEARCH_MARGIN_METERS, axis=1)
        above = over_the_roof & (heights > 0.0) & (heights <= CARGO_SEARCH_HEIGHT_METERS)
        if not above.any():
            continue
        of_prop = np.isin(instances, np.unique(instances[above]))
        inside = vehicle.cargo.contains(points[of_prop], CARGO_MARGIN_METERS)
        top = vehicle.body.local(np.asarray([vehicle.cargo.center]))[0][2] + vehicle.cargo.half_sizes()[2] - halves[2]
        fits.append(
            CargoFit(
                vehicle.identity,
                int(np.count_nonzero(of_prop)),
                int(np.count_nonzero(inside)),
                float(heights[of_prop].min()),
                float(heights[of_prop].max() / top),
            )
        )
    return fits


def pixels_in_front(frame: SensorFrame, camera: CameraModel, body: OrientedBox) -> Pixels:
    rows, columns = projected_pixels(body, camera)
    entry = body.entry_depths(camera.rays(rows, columns))
    in_front = np.isfinite(entry) & (frame.depth[rows, columns] < entry - OCCLUSION_TOLERANCE_METERS)
    return rows[in_front], columns[in_front]


def unclaimed_vehicles(
    frame: SensorFrame, labels: npt.NDArray[np.int32], pixels: Pixels, minimum_width: int
) -> list[UnclaimedRegion]:
    of_nobody = labels[pixels] == NOBODY
    rows, columns = pixels[0][of_nobody], pixels[1][of_nobody]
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
    frame: SensorFrame,
    camera: CameraModel,
    vehicles: Sequence[VehicleSolid],
    labels: npt.NDArray[np.int32],
    pixels: Pixels,
) -> list[VehicleAnnotation]:
    of_somebody = labels[pixels] != NOBODY
    rows, columns = pixels[0][of_somebody], pixels[1][of_somebody]
    owner = labels[rows, columns]
    by_owner = np.argsort(owner, kind="stable")
    ends = np.searchsorted(owner[by_owner], np.arange(len(vehicles) + 1))
    cargos = [cargo_pixels(frame, camera, vehicle.cargo) for vehicle in vehicles]
    cargos_covering = np.zeros(frame.tags.shape, dtype=np.uint8)
    for cargo in cargos:
        cargos_covering[cargo] += 1
    own_cargo = np.zeros(frame.tags.shape, dtype=np.bool_)
    annotations: list[VehicleAnnotation] = []
    for index, vehicle in enumerate(vehicles):
        span = by_owner[ends[index] : ends[index + 1]]
        count = len(span)
        if not count:
            continue
        own_cargo[cargos[index]] = True
        front = pixels_in_front(frame, camera, vehicle.body)
        hidden = (labels[front] != index) & ~own_cargo[front]
        another_cargo = cargos_covering[front] > own_cargo[front]
        by_vehicle = IS_VEHICLE_TAG[frame.tags[front]] | another_cargo
        own_cargo[cargos[index]] = False
        hidden_count = int(np.count_nonzero(hidden))
        hidden_by_vehicles = int(np.count_nonzero(hidden & by_vehicle))
        left, top = int(columns[span].min()), int(rows[span].min())
        box = BoundingBox(left, top, int(columns[span].max()) - left + 1, int(rows[span].max()) - top + 1)
        annotations.append(
            VehicleAnnotation(
                vehicle.identity,
                box,
                count,
                count / (count + hidden_count),
                len(cargos[index][0]),
                count / (count + hidden_by_vehicles),
            )
        )
    return annotations


def vehicle_pixels(frame: SensorFrame) -> Pixels:
    rows, columns = np.nonzero(IS_VEHICLE_TAG[frame.tags])
    return rows, columns


def annotate(frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid]) -> list[VehicleAnnotation]:
    pixels = vehicle_pixels(frame)
    return annotations_of(frame, camera, vehicles, owners(frame, camera, vehicles, pixels), pixels)


def observe(
    frame: SensorFrame, camera: CameraModel, vehicles: Sequence[VehicleSolid], minimum_width: int
) -> Observation:
    pixels = vehicle_pixels(frame)
    labels = owners(frame, camera, vehicles, pixels)
    return Observation(
        annotations_of(frame, camera, vehicles, labels, pixels),
        unclaimed_vehicles(frame, labels, pixels, minimum_width),
        cargo_fits(frame, camera, vehicles),
    )
