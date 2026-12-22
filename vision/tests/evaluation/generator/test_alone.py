from collections.abc import Iterator, Mapping, Sequence

import numpy as np
import pytest

from argos.evaluation.domain.ground_truth import CameraModel, OrientedBox, SensorFrame, VehicleAnnotation, VehicleSolid
from argos.evaluation.domain.junction import CameraPose, StopPoint
from argos.evaluation.domain.planner import PlannedVehicle
from argos.evaluation.domain.traffic import TrafficFailures
from argos.evaluation.generator.alone import (
    measure_hidden_vehicles,
    measurements_needed,
)
from argos.evaluation.generator.ports import CargoTrial, Shot
from argos.vision import BoundingBox

SIZE = 200
CAR, ROAD = 14, 1
SOLID = VehicleSolid(
    "vehicle-01", OrientedBox((10.0, 0.0, 0.0), ((0.5, 0.0, 0.0), (0.0, 5.0, 0.0), (0.0, 0.0, 5.0))), None
)


class AloneRecording:
    def __init__(self, pixels_alone: int, fails: bool = False) -> None:
        self.camera = CameraModel(SIZE, SIZE, 90.0)
        self.details: Mapping[str, object] = {}
        self.asked: list[tuple[int, str]] = []
        self._pixels_alone = pixels_alone
        self._fails = fails

    def shots(self) -> Iterator[Shot]:
        return iter(())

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
        self.asked.append((shot_index, identity))
        if self._fails:
            raise RuntimeError("the vehicle could not be placed alone")
        tags = np.full((SIZE, SIZE), ROAD, dtype=np.uint8)
        instances = np.zeros((SIZE, SIZE), dtype=np.uint32)
        rows, columns = np.unravel_index(np.arange(self._pixels_alone), (50, 100))
        tags[rows + 75, columns + 50] = CAR
        instances[rows + 75, columns + 50] = 7
        return SensorFrame(tags, instances, np.full((SIZE, SIZE), 10.0, dtype=np.float32))


def annotation(width: int = 100, share: float = 0.4, only_vehicles: float = 0.5) -> VehicleAnnotation:
    return VehicleAnnotation("vehicle-01", BoundingBox(50, 75, width, 50), 2000, share, 0, only_vehicles)


def test_a_wide_vehicle_estimated_as_mostly_hidden_is_measured_against_itself_alone() -> None:
    recording = AloneRecording(pixels_alone=3000)

    frames, measured = measure_hidden_vehicles(recording, [[], [annotation()]], [(SOLID,), (SOLID,)])

    [found] = frames[1]
    assert recording.asked == [(1, "vehicle-01")]
    assert found.share_counting_only_vehicles == pytest.approx(2000 / 3000)
    assert found.visible_share == pytest.approx(2000 / (3000 + 1000))
    assert measured == [{"frame_index": 1, "identity": "vehicle-01", "estimated": 0.4, "measured": 0.5}]


@pytest.mark.parametrize("item", [annotation(width=63), annotation(share=0.5)])
def test_narrow_or_clearly_visible_vehicles_keep_the_estimate(item: VehicleAnnotation) -> None:
    recording = AloneRecording(pixels_alone=3000)

    frames, measured = measure_hidden_vehicles(recording, [[item]], [(SOLID,)])

    assert (frames, measured, recording.asked) == ([[item]], [], [])


def test_a_vehicle_that_cannot_be_measured_keeps_the_estimate_and_says_why() -> None:
    recording = AloneRecording(pixels_alone=3000, fails=True)

    frames, measured = measure_hidden_vehicles(recording, [[annotation()]], [(SOLID,)])

    assert frames == [[annotation()]]
    assert measured == [
        {
            "frame_index": 0,
            "identity": "vehicle-01",
            "estimated": 0.4,
            "error": "the vehicle could not be placed alone",
        }
    ]


def test_a_vehicle_that_stays_mostly_hidden_even_with_no_vehicle_in_front_is_not_measured() -> None:
    recording = AloneRecording(pixels_alone=3000)
    behind_scenery = annotation(share=0.4, only_vehicles=1.0)

    frames, measured = measure_hidden_vehicles(recording, [[behind_scenery]], [(SOLID,)])

    assert (frames, measured, recording.asked) == ([[behind_scenery]], [], [])
    assert measurements_needed([[behind_scenery], [annotation()]], [(SOLID,), (SOLID,)]) == 1


def test_a_vehicle_standing_still_is_measured_once_for_all_its_frames() -> None:
    recording = AloneRecording(pixels_alone=3000)
    frames = [[annotation()], [annotation()], [annotation()]]
    solids = [(SOLID,), (SOLID,), (SOLID,)]

    measured_frames, measured = measure_hidden_vehicles(recording, frames, solids)

    assert recording.asked == [(0, "vehicle-01")]
    assert [found.visible_share for [found] in measured_frames] == pytest.approx([0.5] * 3)
    assert [entry["measured"] for entry in measured] == [0.5] * 3
    assert measurements_needed(frames, solids) == 1
