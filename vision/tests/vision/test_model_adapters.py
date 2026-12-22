import numpy as np
import pytest

from argos.vision.domain.detection import Detection
from argos.vision.domain.features import BoundingBox, Feature, VehicleType
from argos.vision.domain.observation import OBSERVED_GROUPS

pytest.importorskip("supervision")
pytest.importorskip("rfdetr")
pytest.importorskip("trackers")
pytest.importorskip("torch")

import supervision as sv

from argos.vision.adapters.rfdetr_detector import VEHICLE_BY_COCO_ID, vehicles_of
from argos.vision.adapters.siglip_observer import PHRASES, group_slices, softmax
from argos.vision.adapters.tracker_adapter import TrackerAdapter, from_library, to_library

CAR = Detection(BoundingBox(100, 100, 80, 50), 0.9, VehicleType.CAR)
OTHER_CAR = Detection(BoundingBox(300, 50, 80, 70), 0.8, VehicleType.TRUCK)


def test_only_the_four_vehicle_classes_of_coco_are_kept_and_van_is_not_among_them() -> None:
    assert VEHICLE_BY_COCO_ID == {
        3: VehicleType.CAR,
        4: VehicleType.MOTORCYCLE,
        6: VehicleType.BUS,
        8: VehicleType.TRUCK,
    }


def test_the_detections_of_the_library_become_boxes_in_pixels_and_other_classes_are_dropped() -> None:
    detections = sv.Detections(
        xyxy=np.array([[10.0, 20.0, 110.0, 70.0], [0.0, 0.0, 5.0, 5.0], [200.0, 100.0, 260.0, 160.0]]),
        confidence=np.array([0.9, 0.8, 0.7]),
        class_id=np.array([3, 15, 8]),
    )

    found = vehicles_of(detections)

    assert found == [
        Detection(BoundingBox(10.0, 20.0, 100.0, 50.0), 0.9, VehicleType.CAR),
        Detection(BoundingBox(200.0, 100.0, 60.0, 60.0), 0.7, VehicleType.TRUCK),
    ]


def test_a_frame_without_detections_gives_an_empty_list() -> None:
    assert vehicles_of(sv.Detections.empty()) == []


def test_the_conversion_to_the_library_and_back_keeps_the_box_the_confidence_and_the_type() -> None:
    converted = to_library([CAR, OTHER_CAR])
    assert converted.confidence is not None
    assert converted.class_id is not None

    back = [
        from_library(corners, float(confidence), int(class_id))
        for corners, confidence, class_id in zip(converted.xyxy, converted.confidence, converted.class_id, strict=True)
    ]

    assert back == [CAR, OTHER_CAR]


@pytest.mark.parametrize("name", ["ocsort", "bytetrack"])
def test_a_tracker_keeps_the_identity_of_a_car_that_moves_and_hides_the_unconfirmed_ones(name: str) -> None:
    tracker = TrackerAdapter.build(name, 10.0, {})
    results = [
        tracker.update([Detection(BoundingBox(100 + step * 5, 100, 80, 50), 0.9, VehicleType.CAR)]) for step in range(6)
    ]

    assert results[0] == []
    identities = {tracked.track_id for result in results[1:] for tracked in result}
    assert len(identities) == 1
    assert all(tracked.detection.vehicle_type == VehicleType.CAR for result in results[1:] for tracked in result)


def test_resetting_the_tracker_restarts_the_identities() -> None:
    tracker = TrackerAdapter.build("ocsort", 10.0, {})
    first = [tracker.update([CAR]) for _ in range(4)]
    tracker.reset()
    second = [tracker.update([CAR]) for _ in range(4)]

    assert first[-1][0].track_id == second[-1][0].track_id == 0


def test_a_tracker_that_does_not_exist_is_refused() -> None:
    with pytest.raises(ValueError, match="tracker must be one of"):
        TrackerAdapter.build("sort", 10.0, {})


def test_the_tracker_version_carries_the_library_version_and_the_settings() -> None:
    version = TrackerAdapter.build("ocsort", 10.0, {"lost_track_buffer": 30}).version

    assert version.name == "ocsort"
    assert version.version.startswith("trackers-")
    assert version.version.endswith("lost_track_buffer=30")


def test_the_phrases_cover_every_value_of_every_group_in_the_same_order() -> None:
    assert {feature: len(phrases) for feature, phrases in PHRASES.items()} == {
        feature: len(values) for feature, values in OBSERVED_GROUPS.items()
    }
    assert len({phrase for phrases in PHRASES.values() for phrase in phrases}) == sum(
        len(values) for values in OBSERVED_GROUPS.values()
    )
    assert "box on the roof" in PHRASES[Feature.CARGO][0]
    assert "empty roof" in PHRASES[Feature.CARGO][1]


def test_each_group_has_its_own_slice_of_the_scores() -> None:
    slices = group_slices()

    assert slices[Feature.BODY_STYLE] == slice(0, 5)
    assert slices[Feature.COLOR] == slice(5, 15)
    assert slices[Feature.CARGO] == slice(15, 17)


def test_the_softmax_of_each_row_sums_to_one_and_keeps_the_order() -> None:
    scores = np.array([[1.0, 3.0, 2.0], [-20.0, -25.0, -22.0]], dtype=np.float32)

    probabilities = softmax(scores)

    assert np.allclose(probabilities.sum(axis=1), 1.0)
    assert probabilities[0].argmax() == 1
    assert probabilities[1].argmax() == 0
