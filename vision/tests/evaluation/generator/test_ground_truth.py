import numpy as np
import pytest

from argos.evaluation.domain.ground_truth import (
    CameraModel,
    OrientedBox,
    SensorFrame,
    VehicleSolid,
    annotate,
    cargo_fits,
)
from argos.vision import BoundingBox

SIZE = 80
CAMERA = CameraModel(SIZE, SIZE, 90.0)
CAR, ROAD, POLE, PROP = 14, 1, 6, 20
DYNAMIC = 21
FAR = 1000.0


def box(forward: float, right: float, up: float, length: float, width: float, height: float) -> OrientedBox:
    return OrientedBox((forward, right, up), ((length / 2, 0.0, 0.0), (0.0, width / 2, 0.0), (0.0, 0.0, height / 2)))


class Scene:
    def __init__(self) -> None:
        self.tags = np.full((SIZE, SIZE), ROAD, dtype=np.uint8)
        self.instances = np.zeros((SIZE, SIZE), dtype=np.uint32)
        self.depth = np.full((SIZE, SIZE), FAR, dtype=np.float32)

    def paint(self, rows: tuple[int, int], columns: tuple[int, int], tag: int, instance: int, depth: float) -> None:
        area = (slice(*rows), slice(*columns))
        self.tags[area] = tag
        self.instances[area] = instance
        self.depth[area] = depth

    def frame(self) -> SensorFrame:
        return SensorFrame(self.tags, self.instances, self.depth)


AHEAD = VehicleSolid("vehicle-01", box(10.5, 0.0, 0.0, 1.0, 5.0, 5.0), None)


def test_a_vehicle_in_the_open_is_fully_visible_with_the_box_of_its_pixels() -> None:
    scene = Scene()
    scene.paint((30, 50), (30, 50), CAR, 7, 10.0)

    [found] = annotate(scene.frame(), CAMERA, [AHEAD])

    assert found.identity == "vehicle-01"
    assert found.box == BoundingBox(30, 30, 20, 20)
    assert found.visible_pixels == 400
    assert found.visible_share == pytest.approx(1.0)


def test_a_pole_in_front_takes_its_pixels_from_the_visible_part() -> None:
    scene = Scene()
    scene.paint((30, 50), (30, 50), CAR, 7, 10.0)
    scene.paint((30, 50), (30, 35), POLE, 9, 5.0)

    [found] = annotate(scene.frame(), CAMERA, [AHEAD])

    assert found.box == BoundingBox(35, 30, 15, 20)
    assert found.visible_pixels == 300
    assert found.visible_share == pytest.approx(0.75)


def test_something_behind_the_vehicle_hides_nothing() -> None:
    scene = Scene()
    scene.paint((30, 50), (30, 40), CAR, 7, 10.0)

    [found] = annotate(scene.frame(), CAMERA, [AHEAD])

    assert found.visible_share == pytest.approx(1.0)


def test_parts_with_their_own_instance_id_belong_to_the_vehicle_that_contains_them() -> None:
    scene = Scene()
    scene.paint((30, 45), (30, 50), CAR, 7, 10.0)
    scene.paint((45, 50), (30, 50), CAR, 8, 10.0)

    [found] = annotate(scene.frame(), CAMERA, [AHEAD])

    assert found.visible_pixels == 400


def test_each_of_two_vehicles_keeps_its_pixels_and_the_far_one_is_partly_hidden() -> None:
    near = VehicleSolid("vehicle-01", box(10.5, -1.25, 0.0, 1.0, 2.5, 5.0), None)
    far = VehicleSolid("vehicle-02", box(20.5, 0.0, 0.0, 1.0, 10.0, 10.0), None)
    scene = Scene()
    scene.paint((30, 50), (30, 50), CAR, 2, 20.0)
    scene.paint((30, 50), (30, 40), CAR, 1, 10.0)

    found = {item.identity: item for item in annotate(scene.frame(), CAMERA, [near, far])}

    assert found["vehicle-01"].visible_pixels == 200
    assert found["vehicle-01"].visible_share == pytest.approx(1.0)
    assert found["vehicle-02"].visible_pixels == 200
    assert found["vehicle-02"].visible_share == pytest.approx(0.5)


def test_the_cargo_on_the_roof_is_counted_and_does_not_hide_its_own_vehicle() -> None:
    cargo = box(10.0, 0.0, 2.0, 0.4, 2.0, 1.0)
    vehicle = VehicleSolid("vehicle-01", AHEAD.body, cargo)
    scene = Scene()
    scene.paint((30, 50), (30, 50), CAR, 7, 10.0)
    scene.paint((30, 34), (36, 44), PROP, 11, 9.8)

    [found] = annotate(scene.frame(), CAMERA, [vehicle])

    assert found.cargo_pixels == 32
    assert found.visible_share == pytest.approx(1.0)
    assert found.visible_pixels == 368


def test_a_vehicle_with_no_visible_pixel_is_not_in_the_ground_truth() -> None:
    scene = Scene()
    scene.paint((30, 50), (30, 50), POLE, 9, 5.0)

    assert annotate(scene.frame(), CAMERA, [AHEAD]) == []


def test_a_vehicle_behind_the_camera_is_ignored_and_one_crossing_its_plane_is_measured() -> None:
    behind = VehicleSolid("vehicle-01", box(-10.0, 0.0, 0.0, 2.0, 2.0, 2.0), None)
    passing = VehicleSolid("vehicle-02", box(1.0, 3.0, 0.0, 4.0, 2.0, 2.0), None)
    scene = Scene()
    scene.paint((35, 45), (70, 80), CAR, 3, 2.5)

    found = annotate(scene.frame(), CAMERA, [behind, passing])

    assert [item.identity for item in found] == ["vehicle-02"]


def test_vehicle_pixels_outside_every_box_are_not_given_to_anyone() -> None:
    scene = Scene()
    scene.paint((0, 10), (0, 10), CAR, 5, 40.0)

    assert annotate(scene.frame(), CAMERA, [AHEAD]) == []


LOADED = VehicleSolid("vehicle-01", AHEAD.body, box(10.0, 0.0, 3.0, 0.4, 2.0, 1.0))
LOADED_ROOF_METERS = 2.5


def test_the_roof_pixels_of_the_vehicle_are_not_counted_as_cargo() -> None:
    cargo = box(10.0, 0.0, 2.0, 0.4, 2.0, 1.0)
    scene = Scene()
    scene.paint((30, 50), (30, 50), CAR, 7, 10.0)

    [found] = annotate(scene.frame(), CAMERA, [VehicleSolid("vehicle-01", AHEAD.body, cargo)])

    assert found.cargo_pixels == 0
    assert found.visible_pixels == 400


def test_a_cargo_resting_on_the_roof_fits_its_box() -> None:
    scene = Scene()
    scene.paint((26, 30), (36, 44), DYNAMIC, 11, 10.0)

    [fit] = cargo_fits(scene.frame(), CAMERA, [LOADED])

    assert (fit.identity, fit.pixels, fit.pixels_inside) == ("vehicle-01", 32, 32)
    assert fit.roof_gap_meters == pytest.approx(0.125, abs=0.01)
    assert fit.height_share == pytest.approx(0.875, abs=0.01)


def test_a_floating_cargo_is_found_above_the_roof_and_outside_its_box() -> None:
    scene = Scene()
    scene.paint((20, 24), (36, 44), DYNAMIC, 11, 10.0)

    [fit] = cargo_fits(scene.frame(), CAMERA, [LOADED])

    assert (fit.pixels, fit.pixels_inside) == (32, 0)
    assert fit.roof_gap_meters == pytest.approx(1.625, abs=0.01)


def test_the_whole_prop_is_measured_and_not_only_what_is_above_the_roof() -> None:
    scene = Scene()
    scene.paint((26, 40), (36, 44), DYNAMIC, 11, 10.0)

    [fit] = cargo_fits(scene.frame(), CAMERA, [LOADED])

    assert fit.pixels == 112
    assert fit.pixels_inside < fit.pixels / 2


def test_objects_of_the_street_beside_the_vehicle_are_not_its_cargo() -> None:
    scene = Scene()
    scene.paint((60, 70), (70, 78), DYNAMIC, 12, 10.0)

    assert cargo_fits(scene.frame(), CAMERA, [LOADED]) == []


def test_a_cargo_sunk_into_the_roof_shows_only_part_of_its_height() -> None:
    scene = Scene()
    scene.paint((29, 33), (36, 44), DYNAMIC, 11, 10.0)

    [fit] = cargo_fits(scene.frame(), CAMERA, [LOADED])

    assert fit.height_share == pytest.approx(0.125, abs=0.01)
