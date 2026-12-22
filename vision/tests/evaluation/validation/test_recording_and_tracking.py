from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth
from argos.evaluation.validation.recording import load_recording, record, save_recording
from argos.evaluation.validation.tracking import (
    form_tracks,
    passage_traces,
    to_box,
    track_recording,
    tracking_frames,
)
from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import BoundingBox, VehicleType
from argos.vision.domain.limits import Limits
from argos.vision.domain.records import ModelVersion
from argos.vision.domain.video import Frame, VideoInfo

VERSION = ModelVersion("rfdetr-small", "1", "a" * 64, "fp16")
KEY = {"video": "abc", "floor": 0.05}
FRAME = np.zeros((4, 4, 3), dtype=np.uint8)


def detection(left: float, confidence: float = 0.9) -> Detection:
    return Detection(BoundingBox(left, 10.0, 50.0, 30.0), confidence, VehicleType.CAR)


class Source:
    def __init__(self, count: int) -> None:
        self._count = count

    def info(self) -> VideoInfo:
        return VideoInfo("cam", "video.webm", 10.0, 4, 4, 1.0)

    def frames(self) -> Iterator[Frame]:
        return iter([FRAME] * self._count)


class ScriptedDetector:
    def __init__(self, script: list[list[Detection]]) -> None:
        self._script = script
        self._next = 0
        self.batches: list[int] = []

    @property
    def version(self) -> ModelVersion:
        return VERSION

    def detect(self, frames: Sequence[Frame]) -> Sequence[Sequence[Detection]]:
        self.batches.append(len(frames))
        taken = self._script[self._next : self._next + len(frames)]
        self._next += len(frames)
        return taken


class CountingTracker:
    def __init__(self) -> None:
        self.resets = 0
        self.seen: list[int] = []

    @property
    def version(self) -> ModelVersion:
        return ModelVersion("tracker", "1")

    def reset(self) -> None:
        self.resets += 1

    def update(self, detections: Sequence[Detection]) -> Sequence[TrackedDetection]:
        self.seen.append(len(detections))
        return [TrackedDetection(index, found) for index, found in enumerate(detections)]


def limits(delay: float = 1.0, minimum_frames: int = 2) -> Limits:
    return Limits(delay, minimum_frames, 0, 1, 0.0, 0.0, 0.0, 0.0, 0.0)


def test_every_frame_of_the_video_gets_its_detections_in_batches() -> None:
    script = [[detection(float(index))] for index in range(20)]
    detector = ScriptedDetector(script)

    recording = record(Source(20), detector, 0.05)

    assert len(recording.frames) == 20
    assert recording.frames[3] == (detection(3.0),)
    assert sum(detector.batches) == 20
    assert max(detector.batches) <= 8
    assert recording.version == VERSION
    assert recording.floor == 0.05


def test_a_saved_recording_is_read_back_equal(tmp_path: Path) -> None:
    recording = record(
        Source(3), ScriptedDetector([[detection(1.0, 0.123456789)], [], [detection(2.0), detection(9.0)]]), 0.05
    )
    path = tmp_path / "cache" / "recording.json"

    save_recording(path, recording, KEY)

    assert load_recording(path, KEY) == recording


def test_a_recording_with_another_key_is_not_reused(tmp_path: Path) -> None:
    path = tmp_path / "recording.json"
    save_recording(path, record(Source(1), ScriptedDetector([[detection(1.0)]]), 0.05), KEY)

    assert load_recording(path, {"video": "other", "floor": 0.05}) is None


def test_a_recording_that_does_not_exist_is_not_reused(tmp_path: Path) -> None:
    assert load_recording(tmp_path / "missing.json", KEY) is None


def test_the_tracker_is_reset_and_only_sees_what_is_above_the_pipeline_threshold() -> None:
    recording = record(
        Source(2),
        ScriptedDetector([[detection(1.0, 0.9), detection(5.0, 0.5), detection(9.0, 0.2)], [detection(1.0, 0.51)]]),
        0.05,
    )
    tracker = CountingTracker()

    tracked = track_recording(recording, tracker)

    assert tracker.resets == 1
    assert tracker.seen == [1, 1]
    assert [len(frame) for frame in tracked] == [1, 1]


def truth_with(counted: dict[str, Box], frames: int) -> ScenarioTruth:
    return ScenarioTruth("val01", "sunny", 10, 4, 4, {}, tuple(FrameTruth(counted, ()) for _ in range(frames)))


def test_the_tracked_boxes_become_boxes_of_the_validation_with_the_truth_of_each_frame() -> None:
    tracked = [(TrackedDetection(7, detection(10.0)),), ()]
    truth = truth_with({"vehicle-01": Box(10.0, 10.0, 50.0, 30.0)}, 2)

    frames = tracking_frames(truth, tracked)

    assert frames[0].tracks == {"7": Box(10.0, 10.0, 50.0, 30.0)}
    assert frames[0].truths == {"vehicle-01": Box(10.0, 10.0, 50.0, 30.0)}
    assert frames[1].tracks == {}


def test_a_box_of_the_vision_converts_to_the_box_of_the_validation() -> None:
    assert to_box(BoundingBox(1.0, 2.0, 3.0, 4.0)) == Box(1.0, 2.0, 3.0, 4.0)


def test_tracks_shorter_than_the_minimum_are_not_passages() -> None:
    tracked = [(TrackedDetection(1, detection(1.0)),)] * 3 + [(TrackedDetection(2, detection(5.0)),)]

    tracks = form_tracks(tracked, limits(minimum_frames=2), 10.0)

    assert [track.track_id for track in tracks] == [1]


def test_a_track_that_reappears_after_the_closing_delay_is_a_new_passage() -> None:
    gone = [()] * 30
    tracked = [(TrackedDetection(1, detection(1.0)),)] * 3 + gone + [(TrackedDetection(1, detection(1.0)),)] * 3

    tracks = form_tracks(tracked, limits(delay=1.0), 10.0)

    assert [track.first_frame_index for track in tracks] == [0, 33]


def test_a_track_that_reappears_inside_the_closing_delay_stays_one_passage() -> None:
    tracked = [(TrackedDetection(1, detection(1.0)),)] * 3 + [()] * 5 + [(TrackedDetection(1, detection(1.0)),)] * 3

    tracks = form_tracks(tracked, limits(delay=1.0), 10.0)

    assert len(tracks) == 1
    assert tracks[0].frame_count == 6


def test_the_trace_of_a_passage_maps_each_frame_to_its_box() -> None:
    tracked = [(TrackedDetection(4, detection(float(index))),) for index in range(3)]
    tracks = form_tracks(tracked, limits(), 10.0)

    traces = passage_traces(tracks, "cam")

    assert traces[0].passage_id == "cam-4-0"
    assert traces[0].boxes == {
        0: Box(0.0, 10.0, 50.0, 30.0),
        1: Box(1.0, 10.0, 50.0, 30.0),
        2: Box(2.0, 10.0, 50.0, 30.0),
    }
