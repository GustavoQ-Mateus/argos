from collections.abc import Mapping, Sequence

import numpy as np
import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth, VehicleTruth
from argos.evaluation.domain.validation.selection import FormationResult
from argos.evaluation.validation.observation import CachedObserver
from argos.evaluation.validation.plan import load_plan
from argos.evaluation.validation.recording import Recording
from argos.evaluation.validation.stages import (
    accuracies_of,
    crop_results,
    crop_variants,
    detection_precision,
    formation_results,
    observe_scenarios,
    phrase_results,
    phrases_with,
    readings_by_scenario,
    summed_tracking,
)
from argos.evaluation.validation.tracking import TrackedFrames
from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import BoundingBox, Feature, VehicleType
from argos.vision.domain.ports import CropReadings
from argos.vision.domain.records import Matrix, ModelVersion
from argos.vision.domain.video import Frame

PLAN = load_plan()
FRAMES = 24
WIDTH, HEIGHT = 400, 200
VERSION = ModelVersion("rfdetr-small", "1", "b" * 64, "fp32")
FAKE_VERSION = ModelVersion("fake-siglip", "1", None, "fp32")
FOUR_FEATURES = 4
CLEAN = FormationResult(1.0, 3, 0.0, 1)


def vehicle_box(index: int) -> BoundingBox:
    return BoundingBox(20.0 + 4 * index, 40.0, 70.0, 45.0)


def truth_of(name: str = "val01", cargo: bool = False) -> ScenarioTruth:
    car = VehicleTruth("v", "car", "suv", "silver", cargo, False, "role")
    frames = tuple(
        FrameTruth({"v": Box(box.left, box.top, box.width, box.height)}, ())
        for box in (vehicle_box(index) for index in range(FRAMES))
    )
    return ScenarioTruth(name, "sunny", 10, WIDTH, HEIGHT, {"v": car}, frames)


def recording_of(extra: bool = False) -> Recording:
    frames: list[tuple[Detection, ...]] = []
    for index in range(FRAMES):
        found = [Detection(vehicle_box(index), 0.9, VehicleType.CAR)]
        if extra:
            found.insert(0, Detection(BoundingBox(300.0, 150.0, 80.0, 40.0), 0.95, VehicleType.CAR))
        frames.append(tuple(found))
    return Recording(VERSION, 0.05, tuple(frames))


def tracked_of(count: int = FRAMES) -> TrackedFrames:
    return [(TrackedDetection(0, Detection(vehicle_box(index), 0.9, VehicleType.CAR)),) for index in range(count)]


def video_frames(_: ScenarioTruth, count: int = FRAMES) -> list[Frame]:
    rng = np.random.default_rng(3)
    return [rng.integers(0, 256, (HEIGHT, WIDTH, 3), dtype=np.uint8) for _ in range(count)]


class FakeSiglip:
    def __init__(self, cargo_phrase_wins: bool = False) -> None:
        self._cargo_phrase_wins = cargo_phrase_wins

    @property
    def version(self) -> ModelVersion:
        return FAKE_VERSION

    def embed(self, crops: Sequence[Frame]) -> Matrix:
        return np.stack([np.array([crop.mean(), 1.0], dtype=np.float32) for crop in crops])

    def readings_of(self, embeddings: Matrix) -> CropReadings:
        count = len(embeddings)
        cargo = [0.9, 0.1] if self._cargo_phrase_wins else [0.1, 0.9]
        probabilities = {
            Feature.BODY_STYLE: np.tile(np.array([1.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float32), (count, 1)),
            Feature.COLOR: np.tile(np.eye(10, dtype=np.float32)[3], (count, 1)),
            Feature.CARGO: np.tile(np.array(cargo, dtype=np.float32), (count, 1)),
        }
        return CropReadings(probabilities, embeddings)

    def observe(self, crops: Sequence[Frame]) -> CropReadings:
        return self.readings_of(self.embed(crops))

    def with_phrases(self, phrases: Mapping[Feature, tuple[str, ...]]) -> "FakeSiglip":
        return FakeSiglip(cargo_phrase_wins=phrases[Feature.CARGO][0].startswith("a car with luggage"))


def test_a_detector_that_finds_only_the_counted_vehicle_scores_one() -> None:
    assert detection_precision([truth_of()], [recording_of()]) == pytest.approx(1.0)


def test_a_confident_detection_over_nothing_lowers_the_precision() -> None:
    assert detection_precision([truth_of()], [recording_of(extra=True)]) < 1.0


def test_a_tracker_that_follows_the_vehicle_scores_one_in_each_scenario_and_in_the_sum() -> None:
    counts = summed_tracking([truth_of("val01"), truth_of("val02")], [tracked_of(), tracked_of()])

    assert counts.hota == pytest.approx(1.0)
    assert counts.identity_switches == 0


def test_every_formation_of_the_grid_gets_a_result_and_a_clean_track_is_never_bad() -> None:
    results = formation_results([truth_of()], [tracked_of()], PLAN)

    assert len(results) == len(PLAN.close_delays) * len(PLAN.minimum_frames)
    assert all(result.bad_rate == 0.0 and result.with_identity == 1 for result in results)


def test_a_minimum_longer_than_the_track_leaves_no_passage_in_that_formation() -> None:
    results = formation_results([truth_of()], [tracked_of(count=4)], PLAN)

    with_identity = {result.min_frames: result.with_identity for result in results}
    assert with_identity[3] == 1
    assert with_identity[max(PLAN.minimum_frames)] == 0


def test_the_crop_variants_cover_the_whole_grid_with_the_chosen_formation() -> None:
    variants = crop_variants(PLAN, FormationResult(2.0, 5, 0.0, 1))

    assert len(variants) == len(PLAN.border_margins) * len(PLAN.crop_widths) * len(PLAN.crop_intervals)
    assert len({variant.point for variant in variants}) == len(variants)
    assert all(
        variant.limits.track_close_delay_seconds == 2.0 and variant.limits.min_track_frames == 5 for variant in variants
    )
    assert all(variant.limits.body_style_confidence == 0.0 for variant in variants)


def test_a_minimum_crop_width_wider_than_the_vehicle_leaves_nothing_to_read_but_the_type() -> None:
    variants = [variant for variant in crop_variants(PLAN, CLEAN) if variant.point[0] == 0]
    observed = observe_scenarios(
        [truth_of()],
        [tracked_of()],
        video_frames,
        {variant.point: variant.limits for variant in variants},
        CachedObserver(FakeSiglip()),
    )

    shares = {
        (result.border_margin_pixels, result.min_crop_width_pixels): result.hit_share
        for result in crop_results([truth_of()], observed)
    }

    assert shares[(0, min(PLAN.crop_widths))] == pytest.approx(1.0)
    assert shares[(0, max(PLAN.crop_widths))] == pytest.approx(1 / FOUR_FEATURES)


def test_the_vehicle_type_and_the_three_features_are_read_and_scored() -> None:
    variant = crop_variants(PLAN, CLEAN)[0]
    observed = observe_scenarios(
        [truth_of()], [tracked_of()], video_frames, {variant.point: variant.limits}, CachedObserver(FakeSiglip())
    )

    readings = readings_by_scenario([truth_of()], observed[variant.point])

    assert accuracies_of(readings) == {"type": 1.0, "body_style": 1.0, "color": 1.0, "cargo": 1.0}


def test_the_phrase_candidate_that_makes_the_model_right_gets_the_higher_share() -> None:
    limits = crop_variants(PLAN, CLEAN)[0].limits

    results = phrase_results(
        [truth_of(cargo=True)], [tracked_of()], video_frames, limits, FakeSiglip(), CachedObserver, PLAN
    )

    cargo = {result.candidate: result.accuracy for result in results[Feature.CARGO]}
    assert cargo == {0: 0.0, 1: 1.0}
    assert {result.accuracy for result in results[Feature.COLOR]} == {1.0}


def test_the_phrases_of_a_choice_replace_only_that_feature() -> None:
    chosen = phrases_with(PLAN, {Feature.CARGO: 1})

    assert chosen[Feature.CARGO] == PLAN.phrases.phrases(Feature.CARGO, 1)
    assert chosen[Feature.BODY_STYLE] == PLAN.phrases.phrases(Feature.BODY_STYLE, 0)


def test_a_video_with_other_frames_than_the_tracking_is_refused() -> None:
    def shorter(truth: ScenarioTruth) -> list[Frame]:
        return video_frames(truth, FRAMES - 3)

    limits = crop_variants(PLAN, CLEAN)[0].limits

    with pytest.raises(ValueError, match="argument"):
        observe_scenarios([truth_of()], [tracked_of()], shorter, {0: limits}, CachedObserver(FakeSiglip()))
