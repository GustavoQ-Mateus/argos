import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import product

from argos.evaluation.domain.framing import project, within_margins
from argos.evaluation.domain.ground_truth import CameraModel, Vector
from argos.evaluation.domain.planner import Role, ScenarioPlan

ARRIVAL_DISTANCE_METERS = 20.0
RED_HOLD_SECONDS = 4.0
STOPPED_METERS_PER_SECOND = 0.2
MINIMUM_TARGET_WIDTH_SHARE = 0.25
MAXIMUM_LAMP_VIEW_DEGREES = 60.0
TARGET_NEVER_STOPPED = "the target never stopped at the red light"
CAR_HALF_LENGTH_METERS = 2.5
CAR_HALF_WIDTH_METERS = 1.1
CAR_HEIGHT_WITH_CARGO_METERS = 2.4
GAP_BEHIND_THE_STOP_LINE_METERS = 0.5
CAMERA_PLACEMENTS = (
    (-9.0, 5.0, 3.5),
    (-13.0, 6.0, 5.0),
    (-11.0, 3.0, 4.5),
    (9.0, 5.0, 3.5),
    (13.0, 6.0, 5.0),
    (0.0, 10.0, 3.5),
)


@dataclass(frozen=True, slots=True)
class StopPoint:
    light_id: int
    junction_id: int
    position: Vector
    forward: Vector
    light_boxes: tuple[tuple[Vector, ...], ...]
    neighbour_side: int


@dataclass(frozen=True, slots=True)
class CameraPose:
    position: Vector
    pitch_degrees: float
    yaw_degrees: float
    points: tuple[Vector, ...]
    light_points: tuple[Vector, ...]
    target_width_share: float


class LightPhase(StrEnum):
    APPROACHING = "approaching"
    HOLDING = "holding"
    RELEASED = "released"


class LightCycle:
    def __init__(self) -> None:
        self._phase = LightPhase.APPROACHING
        self._still_since: float | None = None
        self.stopped = False

    def step(self, seconds: float, distance_to_line_meters: float, speed_meters_per_second: float) -> LightPhase:
        if self._phase is LightPhase.APPROACHING and distance_to_line_meters <= ARRIVAL_DISTANCE_METERS:
            self._phase = LightPhase.HOLDING
        elif self._phase is LightPhase.HOLDING:
            self._wait(seconds, speed_meters_per_second)
        return self._phase

    def _wait(self, seconds: float, speed_meters_per_second: float) -> None:
        if speed_meters_per_second > STOPPED_METERS_PER_SECOND:
            self._still_since = None
            return
        if self._still_since is None:
            self._still_since = seconds
        if seconds - self._still_since >= RED_HOLD_SECONDS:
            self._phase = LightPhase.RELEASED
            self.stopped = True


def distinct_junctions(points: Sequence[StopPoint]) -> list[StopPoint]:
    chosen: dict[int, StopPoint] = {}
    for point in sorted(points, key=lambda item: tuple(round(value, 1) for value in item.position)):
        chosen.setdefault(point.junction_id, point)
    return list(chosen.values())


def offset_from_stop(point: StopPoint, along: float, right: float, up: float) -> Vector:
    forward_x, forward_y = point.forward[0], point.forward[1]
    x, y, z = point.position
    return (x + forward_x * along - forward_y * right, y + forward_y * along + forward_x * right, z + up)


def stopped_car_center_along() -> float:
    return -(CAR_HALF_LENGTH_METERS + GAP_BEHIND_THE_STOP_LINE_METERS)


def stopped_car_corners(point: StopPoint) -> tuple[Vector, ...]:
    middle = stopped_car_center_along()
    return tuple(
        offset_from_stop(point, middle + along * CAR_HALF_LENGTH_METERS, right * CAR_HALF_WIDTH_METERS, up)
        for along, right, up in product((-1.0, 1.0), (-1.0, 1.0), (0.0, CAR_HEIGHT_WITH_CARGO_METERS))
    )


def aim_at(position: Vector, points: Sequence[Vector]) -> tuple[float, float]:
    directions = [(point[0] - position[0], point[1] - position[1], point[2] - position[2]) for point in points]
    reference = math.atan2(directions[0][1], directions[0][0])
    turns = [math.remainder(math.atan2(y, x) - reference, math.tau) for x, y, _ in directions]
    climbs = [math.atan2(z, math.hypot(x, y)) for x, y, z in directions]
    yaw = reference + (min(turns) + max(turns)) / 2.0
    return math.degrees((min(climbs) + max(climbs)) / 2.0), math.degrees(yaw)


def shows_the_lamps(point: StopPoint, position: Vector, light_box: tuple[Vector, ...]) -> bool:
    x, y = (sum(corner[axis] for corner in light_box) / len(light_box) - position[axis] for axis in (0, 1))
    ahead = x * point.forward[0] + y * point.forward[1]
    return ahead >= math.hypot(x, y) * math.cos(math.radians(MAXIMUM_LAMP_VIEW_DEGREES))


def camera_pose(
    point: StopPoint, camera: CameraModel, placement: Vector, light_box: tuple[Vector, ...]
) -> CameraPose | None:
    along, right, up = placement
    position = offset_from_stop(point, stopped_car_center_along() + along, right, up)
    if not shows_the_lamps(point, position, light_box):
        return None
    car = stopped_car_corners(point)
    points = (*car, *light_box)
    pitch, yaw = aim_at(position, points)
    columns, rows, depth = project(position, pitch, yaw, camera, points)
    if depth.min() <= 0.0 or not within_margins(columns, rows, camera):
        return None
    share = float(columns[: len(car)].max() - columns[: len(car)].min()) / camera.width
    if share < MINIMUM_TARGET_WIDTH_SHARE:
        return None
    return CameraPose(position, pitch, yaw, points, light_box, share)


def camera_poses(point: StopPoint, camera: CameraModel) -> list[CameraPose]:
    away = -point.neighbour_side or 1
    found: list[tuple[bool, float, CameraPose]] = []
    for (along, right, up), side, light_box in product(CAMERA_PLACEMENTS, (away, -away), point.light_boxes):
        pose = camera_pose(point, camera, (along, right * side, up), light_box)
        if pose is not None:
            found.append((side != away, -pose.target_width_share, pose))
    return [pose for _, _, pose in sorted(found, key=lambda item: (item[0], item[1]))]


def clear_the_lane(plan: ScenarioPlan) -> ScenarioPlan:
    target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
    vehicles = tuple(
        replace(vehicle, lane=1) if vehicle.entry_seconds < target.entry_seconds else vehicle
        for vehicle in plan.vehicles
    )
    return replace(
        plan, vehicles=tuple(replace(item, lane=0) if item.role == Role.TARGET else item for item in vehicles)
    )
