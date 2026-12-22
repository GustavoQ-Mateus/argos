from collections.abc import Sequence
from typing import Any

import numpy as np

from argos.evaluation.assessment.execution import (
    Execution,
    OpenedSearch,
    Pipeline,
    Ports,
    SearchSettings,
    run_execution,
)
from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth, VehicleTruth
from argos.evaluation.validation.recording import Recording
from argos.evaluation.validation.runner import Probes
from argos.matching.domain.search import Aggregation
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    IndexedPassage,
    IndexedVideo,
    ModelVersion,
    ObservedFeature,
    Passage,
    TrackedBox,
    VehicleType,
    VideoInfo,
)
from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.records import ProcessResult, StageSeconds

FRAMES = 4
TARGET_BOX = Box(100, 100, 200, 100)
OTHER_BOX = Box(600, 100, 200, 100)
DETECTOR = ModelVersion("rf-detr", "small", "d" * 64, "fp32")
OBSERVER = ModelVersion("siglip2", "base", "e" * 64, "fp16")
TRACKER = ModelVersion("bytetrack", "trackers-2.6.1")
SETTINGS = SearchSettings(Aggregation.MAX, 5, 0.5)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeEncoder:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self.version = OBSERVER

    def encode(self, text: str) -> np.ndarray:
        self._clock.now += 0.01
        return np.array([1.0, 0.0], dtype=np.float32)


class Source:
    def __init__(self, video: IndexedVideo) -> None:
        self._video = video

    def load(self) -> tuple[IndexedVideo, ...]:
        return (self._video,)


class FakeTracker:
    version = TRACKER

    def update(self, detections: Sequence[Detection]) -> list[TrackedDetection]:
        return [TrackedDetection(index, found) for index, found in enumerate(detections)]

    def reset(self) -> None:
        return None


def truth(name: str) -> ScenarioTruth:
    vehicles = {
        "target": VehicleTruth("target", "car", "suv", "gray", True, False, "target"),
        "other": VehicleTruth("other", "car", "sedan", "white", False, False, "filler"),
    }
    frames = tuple(FrameTruth({"target": TARGET_BOX, "other": OTHER_BOX}, ()) for _ in range(FRAMES))
    return ScenarioTruth(name, "sunny", 10, 1920, 1080, vehicles, frames)


def passage(scenario: str, name: str, box: Box, color: Color, body: BodyStyle, cargo: bool) -> IndexedPassage:
    boxes = tuple(
        TrackedBox(index, index / 10, BoundingBox(box.left, box.top, box.width, box.height), 0.9)
        for index in range(FRAMES)
    )
    features = (
        ObservedFeature.observed(Feature.VEHICLE_TYPE, VehicleType.CAR, 0.9),
        ObservedFeature.observed(Feature.BODY_STYLE, body, 0.9),
        ObservedFeature.observed(Feature.COLOR, color, 0.9),
        ObservedFeature.observed(Feature.CARGO, cargo, 0.9),
    )
    return IndexedPassage(
        Passage(f"{scenario}-{name}", scenario, name, 0.0, 0.3, boxes, features), np.ones((1, 2), dtype=np.float32)
    )


class FakePipeline:
    def __init__(self, clock: Clock, log: list[str], other_color: Color = Color.WHITE) -> None:
        self._clock = clock
        self._log = log
        self._other_color = other_color

    def warm_up(self, name: str) -> None:
        self._log.append(f"warm_up {name}")
        self._clock.now += 100.0

    def process(self, name: str) -> ProcessResult:
        self._log.append(f"process {name}")
        self._clock.now += 0.4
        info = VideoInfo(name, f"scenarios/{name}/video.webm", 10.0, 1920, 1080, 0.4)
        passages = (
            passage(name, "target", TARGET_BOX, Color.GRAY, BodyStyle.SUV, True),
            passage(name, "other", OTHER_BOX, self._other_color, BodyStyle.SEDAN, False),
        )
        return ProcessResult(
            IndexedVideo(info, (DETECTOR, TRACKER, OBSERVER), passages), FRAMES, StageSeconds(0, 0, 0, 0, 0)
        )

    def record(self, name: str) -> Recording:
        found = tuple(
            Detection(BoundingBox(box.left, box.top, box.width, box.height), 0.9, VehicleType.CAR)
            for box in (TARGET_BOX, OTHER_BOX)
        )
        return Recording(DETECTOR, 0.05, tuple(found for _ in range(FRAMES)))

    def new_tracker(self, frames_per_second: float) -> FakeTracker:
        return FakeTracker()


def ports(clock: Clock | None = None, log: list[str] | None = None, other_color: Color = Color.WHITE) -> Ports:
    clock = clock or Clock()
    log = log if log is not None else []
    pipeline: Pipeline = FakePipeline(clock, log, other_color)

    stored: list[IndexedVideo] = []

    def store(videos: Sequence[IndexedVideo]) -> None:
        log.append("store")
        stored[:] = videos

    def open_search() -> OpenedSearch:
        log.append("open_search")
        clock.now += 2.0
        return OpenedSearch(tuple(Source(video) for video in stored), FakeEncoder(clock))

    probes = Probes(
        clock=clock,
        reset_memory=lambda: log.append("reset_memory"),
        peak_memory_bytes=lambda: 3 * 1024**3,
        release=lambda: log.append("release"),
    )
    return Ports(pipeline, store, open_search, probes)


def execute(clock: Clock | None = None, log: list[str] | None = None, other_color: Color = Color.WHITE) -> Execution:
    names = ("eval01", "eval02")
    return run_execution(names, {name: truth(name) for name in names}, ports(clock, log, other_color), SETTINGS)


def limits_document(**changes: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "status": "validated",
        "models": {
            "detector_size": "small",
            "detector_precision": "fp32",
            "tracker": "bytetrack",
            "siglip_precision": "fp16",
            "phrases": {"body_style": ["an SUV", "a sedan"], "color": ["a gray car"], "cargo": ["a box", "empty"]},
        },
        "detector": {"detection_threshold": {"value": 0.5, "origin": "plan"}},
        "tracker": {"bytetrack": {"lost_track_buffer": {"value": 30, "origin": "default"}}},
        "limits": {
            "track_close_delay_seconds": {"value": 1.0, "origin": "x"},
            "min_track_frames": {"value": 3, "origin": "x"},
            "border_margin_pixels": {"value": 32, "origin": "x"},
            "min_crop_width_pixels": {"value": 96, "origin": "x"},
            "min_crop_interval_seconds": {"value": 0.5, "origin": "x"},
            "type_confidence": {"value": 0.4, "origin": "x"},
            "body_style_confidence": {"value": 0.5, "origin": "x"},
            "color_confidence": {"value": 0.5, "origin": "x"},
            "cargo_confidence": {"value": 0.6, "origin": "x"},
        },
    }
    document.update(changes)
    return document
