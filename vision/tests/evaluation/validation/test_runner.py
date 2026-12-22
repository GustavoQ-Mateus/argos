from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

import numpy as np
import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import (
    AlignmentError,
    FrameTruth,
    ScenarioTruth,
    VehicleTruth,
)
from argos.evaluation.domain.validation.selection import DetectorResult
from argos.evaluation.validation.plan import load_plan
from argos.evaluation.validation.runner import FINAL_REPEATS, Ports, Probes, run_validation
from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import BoundingBox, Feature, VehicleType
from argos.vision.domain.ports import CropReadings
from argos.vision.domain.records import Matrix, ModelVersion
from argos.vision.domain.video import Frame, VideoInfo

PLAN = load_plan()
FRAMES = 24
WIDTH, HEIGHT = 400, 200
FRAME_RATE = 10.0
SECONDS_PER_FRAME = {"nano": 0.01, "small": 0.02, "medium": 0.04}
ONE_GIGABYTE = 1024**3
SILVER = 3


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def vehicle_box(index: int) -> BoundingBox:
    return BoundingBox(20.0 + 4 * index, 40.0, 70.0, 45.0)


def truth_of(name: str) -> ScenarioTruth:
    car = VehicleTruth("v", "car", "suv", "silver", False, False, "role")
    frames = tuple(
        FrameTruth({"v": Box(box.left, box.top, box.width, box.height)}, ())
        for box in (vehicle_box(index) for index in range(FRAMES))
    )
    return ScenarioTruth(name, "sunny", 10, WIDTH, HEIGHT, {"v": car}, frames)


class FakeSource:
    def info(self) -> VideoInfo:
        return VideoInfo("cam", "video.webm", FRAME_RATE, WIDTH, HEIGHT, FRAMES / FRAME_RATE)

    def frames(self) -> Iterator[Frame]:
        return (np.full((HEIGHT, WIDTH, 3), index, dtype=np.uint8) for index in range(FRAMES))


class FakeDetector:
    def __init__(self, clock: Clock, size: str, precision: str, threshold: float, misses: bool) -> None:
        self._clock = clock
        self._size = size
        self._precision = precision
        self._threshold = threshold
        self._misses = misses

    @property
    def version(self) -> ModelVersion:
        return ModelVersion(f"fake-{self._size}", "1", None, self._precision)

    def detect(self, frames: Sequence[Frame]) -> Sequence[Sequence[Detection]]:
        self._clock.now += SECONDS_PER_FRAME[self._size] * len(frames)
        found: list[list[Detection]] = []
        for frame in frames:
            index = int(frame[0, 0, 0])
            if self._misses and self._precision == "fp16" and index % 2 == 0:
                found.append([])
                continue
            found.append([Detection(vehicle_box(index), 0.9, VehicleType.CAR)])
        return found


class FakeTracker:
    @property
    def version(self) -> ModelVersion:
        return ModelVersion("fake-tracker", "1", None, "fp32")

    def update(self, detections: Sequence[Detection]) -> Sequence[TrackedDetection]:
        return [TrackedDetection(0, found) for found in detections]

    def reset(self) -> None:
        return None


class FakeSiglip:
    @property
    def version(self) -> ModelVersion:
        return ModelVersion("fake-siglip", "1", None, "fp32")

    def embed(self, crops: Sequence[Frame]) -> Matrix:
        return np.stack([np.array([crop.mean(), 1.0], dtype=np.float32) for crop in crops])

    def readings_of(self, embeddings: Matrix) -> CropReadings:
        count = len(embeddings)
        probabilities = {
            Feature.BODY_STYLE: np.tile(np.array([1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float32), (count, 1)),
            Feature.COLOR: np.tile(np.eye(10, dtype=np.float32)[SILVER], (count, 1)),
            Feature.CARGO: np.tile(np.array([0.1, 0.9], dtype=np.float32), (count, 1)),
        }
        return CropReadings(probabilities, embeddings)

    def observe(self, crops: Sequence[Frame]) -> CropReadings:
        return self.readings_of(self.embed(crops))

    def with_phrases(self, phrases: Mapping[Feature, tuple[str, ...]]) -> "FakeSiglip":
        return FakeSiglip()


def ports_of(clock: Clock, recorded: list[str], misses: bool = False, detectors: list[str] | None = None) -> Ports:
    def build_detector(size: str, precision: str, threshold: float) -> FakeDetector:
        if detectors is not None:
            detectors.append(f"{size}-{precision}-{threshold}")
        return FakeDetector(clock, size, precision, threshold, misses)

    return Ports(
        source_of=lambda _: FakeSource(),
        detector=build_detector,
        tracker=lambda _name, _rate: FakeTracker(),
        observer=lambda _precision: FakeSiglip(),
        record=lambda stage, parameters, metrics: recorded.append(stage),
        probes=Probes(clock, lambda: None, lambda: ONE_GIGABYTE, lambda: None),
    )


TRUTHS = [truth_of("val01"), truth_of("val02")]
HASHES = {"val01": "a" * 64, "val02": "b" * 64}


def test_the_whole_selection_runs_and_picks_the_fastest_detector_when_nothing_else_differs(tmp_path: Path) -> None:
    recorded: list[str] = []

    outcome = run_validation(TRUTHS, HASHES, PLAN, ports_of(Clock(), recorded), tmp_path)

    assert outcome.detector.size == "nano"
    assert outcome.detector.precision == "fp16"
    assert outcome.detector_reverted_to_reference is False
    assert outcome.tracker.hota == pytest.approx(1.0)
    assert outcome.formation.bad_rate == 0.0
    assert outcome.siglip_precision == "fp16"
    assert outcome.limits.type_confidence == min(PLAN.confidence_grid)
    assert outcome.limits.cargo_confidence == min(PLAN.confidence_grid)
    assert len(outcome.final.runs) == FINAL_REPEATS
    assert all(run.passages == outcome.final.passages_in_selection for run in outcome.final.runs)
    assert {"detector", "tracker", "crops", "phrases", "siglip_precision", "confidence", "final"} <= set(recorded)
    assert recorded.count("detector") == len(PLAN.sizes) * len(PLAN.precisions)
    assert recorded.count("crops") == 48


def test_a_detector_that_loses_precision_in_half_precision_stays_in_full_precision(tmp_path: Path) -> None:
    outcome = run_validation(TRUTHS, HASHES, PLAN, ports_of(Clock(), [], misses=True), tmp_path)

    assert outcome.detector.precision == "fp32"


def test_a_second_run_reuses_the_recordings_and_loads_the_detector_only_to_measure(tmp_path: Path) -> None:
    first: list[str] = []
    second: list[str] = []
    run_validation(TRUTHS, HASHES, PLAN, ports_of(Clock(), [], detectors=first), tmp_path)

    run_validation(TRUTHS, HASHES, PLAN, ports_of(Clock(), [], detectors=second), tmp_path)

    floor = str(PLAN.score_floor)
    assert any(entry.endswith(floor) for entry in first)
    assert not any(entry.endswith(floor) for entry in second)


def test_a_video_that_does_not_match_the_ground_truth_is_refused(tmp_path: Path) -> None:
    short = truth_of("val01")
    short = ScenarioTruth(
        short.name, short.weather, short.frames_per_second, short.width, short.height, short.vehicles, short.frames[:-1]
    )

    with pytest.raises(AlignmentError) as caught:
        run_validation([short], {"val01": "a" * 64}, PLAN, ports_of(Clock(), []), tmp_path)

    assert caught.value.code == "frame_count"


def test_a_fixed_detector_skips_the_choice_of_the_detector_and_keeps_the_rest_of_the_chain(tmp_path: Path) -> None:
    fixed = DetectorResult("small", "fp32", 0.95, 0.83, 61.0, 1.8)
    recorded: list[str] = []
    detectors: list[str] = []

    outcome = run_validation(
        TRUTHS, HASHES, PLAN, ports_of(Clock(), recorded, detectors=detectors), tmp_path, fixed_detector=fixed
    )

    assert outcome.detector == fixed
    assert outcome.detector_reverted_to_reference is False
    assert "detector" not in recorded
    assert {"tracker", "crops", "phrases", "confidence", "final"} <= set(recorded)
    assert {entry.split("-")[0] for entry in detectors} == {"small"}
    assert outcome.limits.min_track_frames in PLAN.minimum_frames
