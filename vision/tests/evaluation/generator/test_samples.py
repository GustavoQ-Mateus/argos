from collections.abc import Iterator, Mapping, Sequence

import numpy as np
import pytest

from argos.evaluation.domain.ground_truth import CameraModel, OrientedBox, SensorFrame, VehicleSolid
from argos.evaluation.domain.junction import CameraPose, StopPoint
from argos.evaluation.domain.planner import PlannedVehicle
from argos.evaluation.domain.traffic import TrafficFailures
from argos.evaluation.generator.ports import CargoTrial, Shot
from argos.evaluation.generator.samples import fits_the_frame, watch_target

WIDTH, HEIGHT = 640, 360
CAMERA = CameraModel(WIDTH, HEIGHT, 90.0)
CAR, ROAD, VEGETATION = 14, 1, 9


def box(forward: float, right: float, up: float, width: float, height: float) -> OrientedBox:
    return OrientedBox((forward, right, up), ((0.5, 0.0, 0.0), (0.0, width / 2, 0.0), (0.0, 0.0, height / 2)))


def shot(distance: float, right: float, behind_a_branch: bool = False) -> Shot:
    body = box(distance, right, 0.0, 4.0, 2.0)
    tags = np.full((HEIGHT, WIDTH), ROAD, dtype=np.uint8)
    instances = np.zeros((HEIGHT, WIDTH), dtype=np.uint32)
    depth = np.full((HEIGHT, WIDTH), 100.0, dtype=np.float32)
    focal = CAMERA.focal_length
    left = round(WIDTH / 2 + focal * (right - 2.0) / distance)
    edge = round(WIDTH / 2 + focal * (right + 2.0) / distance)
    half_height = round(focal / distance)
    area = (slice(HEIGHT // 2 - half_height, HEIGHT // 2 + half_height), slice(max(0, left), min(WIDTH, edge)))
    tags[area], instances[area], depth[area] = CAR, 7, distance
    if behind_a_branch:
        branch = (slice(HEIGHT // 2 - half_height, HEIGHT // 2), area[1])
        tags[branch], instances[branch], depth[branch] = VEGETATION, 0, 2.0
    return Shot(b"", SensorFrame(tags, instances, depth), (VehicleSolid("vehicle-01", body, None),))


class Shots:
    def __init__(self, *shots: Shot) -> None:
        self.camera = CAMERA
        self.details: Mapping[str, object] = {}
        self._shots = shots

    def shots(self) -> Iterator[Shot]:
        return iter(self._shots)

    @property
    def traffic(self) -> TrafficFailures:
        return TrafficFailures()

    def try_cargo(self, vehicle: PlannedVehicle) -> CargoTrial | None:
        raise NotImplementedError

    def stop_points(self) -> Sequence[StopPoint]:
        raise NotImplementedError

    def stage(self, stop: StopPoint, pose: CameraPose, vehicle: PlannedVehicle) -> Shot | None:
        raise NotImplementedError

    def film_at(self, stop: StopPoint, pose: CameraPose) -> None:
        raise NotImplementedError

    def portrait(self, model: str, rgb: tuple[int, int, int]) -> Shot:
        raise NotImplementedError

    def alone(self, shot_index: int, identity: str) -> SensorFrame:
        raise NotImplementedError


@pytest.mark.parametrize(
    ("body", "cargo", "whole"),
    [
        (box(10.0, 0.0, 0.0, 4.0, 2.0), None, True),
        (box(10.0, 9.0, 0.0, 4.0, 2.0), None, False),
        (box(10.0, 7.6, 0.0, 4.0, 2.0), None, False),
        (box(10.0, 0.0, 0.0, 4.0, 2.0), box(10.0, 0.0, 6.0, 1.0, 1.0), False),
        (box(0.0, 0.0, 0.0, 4.0, 2.0), None, False),
    ],
)
def test_a_vehicle_is_whole_only_with_its_body_and_cargo_clear_of_the_edges(
    body: OrientedBox, cargo: OrientedBox | None, whole: bool
) -> None:
    assert fits_the_frame(VehicleSolid("vehicle-01", body, cargo), CAMERA) is whole


def test_the_sample_takes_the_widest_frame_where_the_target_is_whole() -> None:
    far, near, cut = shot(12.0, 0.0), shot(9.0, 0.0), shot(5.0, 3.5)

    watch = watch_target(Shots(far, near, cut), "vehicle-01", 9.0)

    assert watch.best is not None
    assert (watch.best.index, watch.best_shot) == (1, near)


def test_the_sample_skips_a_wider_frame_where_something_covers_the_target() -> None:
    clear, covered = shot(12.0, 0.0), shot(9.0, 0.0, behind_a_branch=True)

    watch = watch_target(Shots(clear, covered), "vehicle-01", 9.0)

    assert watch.best is not None
    assert (watch.best.index, watch.best_shot) == (0, clear)


def test_a_target_that_is_never_whole_leaves_no_best_frame() -> None:
    watch = watch_target(Shots(shot(5.0, 3.5)), "vehicle-01", 9.0)

    assert watch.best is None
    assert watch.nearest_to_the_aim is not None
