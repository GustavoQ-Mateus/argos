import numpy as np
import pytest

from argos.vision.domain.detection import Detection
from argos.vision.domain.features import BoundingBox, VehicleType
from argos.vision.domain.recorded import RecordedDetector, RecordingExhaustedError
from argos.vision.domain.records import ModelVersion

VERSION = ModelVersion("rfdetr-medium", "1", "0" * 64, "fp32")
FRAME = np.zeros((4, 4, 3), dtype=np.uint8)


def detection(confidence: float, left: float = 0.0) -> Detection:
    return Detection(BoundingBox(left, 0.0, 10.0, 10.0), confidence, VehicleType.CAR)


def frames(count: int) -> list[np.ndarray]:
    return [FRAME] * count


def test_the_recording_is_given_back_in_order_frame_by_frame() -> None:
    first, second = [detection(0.9)], [detection(0.8, left=5.0)]
    detector = RecordedDetector([first, second], VERSION, 0.5)

    assert detector.detect(frames(1)) == [first]
    assert detector.detect(frames(1)) == [second]


def test_a_batch_takes_as_many_recorded_frames_as_it_has_frames() -> None:
    recorded = [[detection(0.9)], [], [detection(0.7)]]
    detector = RecordedDetector(recorded, VERSION, 0.5)

    assert detector.detect(frames(2)) == [recorded[0], recorded[1]]
    assert detector.detect(frames(1)) == [recorded[2]]


def test_only_what_is_strictly_above_the_threshold_is_kept_like_the_library_does() -> None:
    detector = RecordedDetector([[detection(0.5), detection(0.5001), detection(0.05)]], VERSION, 0.5)

    kept = detector.detect(frames(1))[0]

    assert [found.confidence for found in kept] == [0.5001]


def test_a_recording_at_a_low_threshold_filtered_higher_gives_what_a_run_at_the_higher_threshold_gives() -> None:
    scores = [0.97, 0.62, 0.51, 0.49, 0.2, 0.06]
    floor = RecordedDetector([[detection(score, left=index) for index, score in enumerate(scores)]], VERSION, 0.05)
    live = [
        found
        for found in (detection(score, left=index) for index, score in enumerate(scores))
        if found.confidence > 0.5
    ]
    replay = RecordedDetector(floor.detect(frames(1)), VERSION, 0.5)

    assert replay.detect(frames(1))[0] == live


def test_asking_for_more_frames_than_were_recorded_is_refused() -> None:
    detector = RecordedDetector([[detection(0.9)]], VERSION, 0.5)

    with pytest.raises(RecordingExhaustedError):
        detector.detect(frames(2))


def test_the_version_is_the_one_of_the_detector_that_made_the_recording() -> None:
    assert RecordedDetector([], VERSION, 0.5).version == VERSION
