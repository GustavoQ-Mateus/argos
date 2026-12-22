from collections.abc import Sequence
from dataclasses import replace

import numpy as np
import pytest

from argos.evaluation.assessment.execution import (
    Execution,
    OpenedSearch,
    Pipeline,
    Ports,
    SearchSettings,
    compare,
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

    def open_search(videos: Sequence[IndexedVideo]) -> OpenedSearch:
        log.append("open_search")
        clock.now += 2.0
        return OpenedSearch(tuple(Source(video) for video in videos), FakeEncoder(clock))

    probes = Probes(
        clock=clock,
        reset_memory=lambda: log.append("reset_memory"),
        peak_memory_bytes=lambda: 3 * 1024**3,
        release=lambda: log.append("release"),
    )
    return Ports(pipeline, open_search, probes)


def execute(clock: Clock | None = None, log: list[str] | None = None, other_color: Color = Color.WHITE) -> Execution:
    names = ("eval01", "eval02")
    return run_execution(names, {name: truth(name) for name in names}, ports(clock, log, other_color), SETTINGS)


def test_the_speed_is_the_frames_over_the_wall_time_of_the_whole_flow_without_the_warm_up() -> None:
    execution = execute()

    assert execution.performance.frames_per_second == pytest.approx(2 * FRAMES / 0.8)


def test_the_peak_memory_is_read_in_gigabytes_after_the_run() -> None:
    assert execute().performance.peak_memory_gigabytes == pytest.approx(3.0)


def test_the_memory_is_released_and_warmed_up_before_the_peak_is_reset_and_the_clock_starts() -> None:
    log: list[str] = []

    execute(log=log)

    assert log[:5] == ["release", "warm_up eval01", "reset_memory", "process eval01", "process eval02"]


def test_the_opening_of_the_search_is_timed_apart_from_the_speed() -> None:
    execution = execute()

    assert execution.opening_seconds == pytest.approx(2.0)
    assert execution.performance.frames_per_second == pytest.approx(10.0)


def test_one_hundred_searches_are_timed_over_all_the_scenarios_with_the_phrases_of_the_targets() -> None:
    execution = execute()

    assert execution.timing.count == 100
    assert execution.performance.search_p95_seconds == pytest.approx(0.01)


def test_the_target_comes_first_for_the_search_in_each_scenario_and_language() -> None:
    execution = execute()

    for measurement in execution.measurements:
        assert measurement.ranks["pt-BR"].search == 1
        assert measurement.ranks["en"].search == 1
    assert execution.measures.search["pt-BR"]["search"].first == 2


def test_the_detection_and_the_tracking_are_scored_on_the_recordings() -> None:
    execution = execute()

    assert execution.detection_ap50 == pytest.approx(1.0)
    assert execution.measures.hota == pytest.approx(1.0)
    assert execution.measures.identity_switches == 0


def test_the_models_with_weights_are_listed_once_and_the_tracker_without_a_file_is_left_to_the_libraries() -> None:
    names = [model.name for model in execute().models]

    assert names == ["rf-detr", "siglip2"]


def test_the_order_of_the_candidates_is_kept_for_each_scenario_and_language() -> None:
    orders = execute().orders

    assert set(orders) == {"eval01/pt-BR", "eval01/en", "eval02/pt-BR", "eval02/en"}
    assert orders["eval01/pt-BR"][0] == "eval01-target"


def test_two_equal_executions_are_identical() -> None:
    comparison = compare(execute(), execute())

    assert comparison.identical
    assert comparison.differences == ()


def test_a_different_order_of_candidates_is_reported_with_where_it_changed() -> None:
    first = execute()
    changed = dict(first.orders)
    changed["eval02/en"] = tuple(reversed(changed["eval02/en"]))

    comparison = compare(first, replace(first, orders=changed))

    assert not comparison.identical
    assert comparison.differences == ("candidate order of eval02/en",)


def test_a_different_accuracy_is_reported_by_the_name_of_the_measure() -> None:
    first = execute()
    other = execute(other_color=Color.GRAY)

    comparison = compare(first, other)

    assert not comparison.identical
    assert any(difference.startswith("measure ") for difference in comparison.differences)


def test_the_speed_and_the_times_do_not_count_as_a_difference() -> None:
    first = execute()
    slower = replace(first, performance=replace(first.performance, frames_per_second=1.0), opening_seconds=99.0)

    assert compare(first, slower).identical
