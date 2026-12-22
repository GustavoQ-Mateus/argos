from collections.abc import Sequence

import numpy as np

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.passage_quality import PassageMatch, PassageTrace
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth, VehicleTruth
from argos.evaluation.validation.observation import CachedObserver, ObservedPassage, crop_key, observe_variants
from argos.evaluation.validation.readings import readings_of, van_types
from argos.evaluation.validation.tracking import TrackedFrames
from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    NotObservedReason,
    ObservedFeature,
    VehicleType,
)
from argos.vision.domain.limits import Limits
from argos.vision.domain.observation import Observation
from argos.vision.domain.ports import CropReadings
from argos.vision.domain.records import Matrix, ModelVersion
from argos.vision.domain.video import Frame

DIMENSION = 3
VERSION = ModelVersion("fake-siglip", "1", None, "fp32")


class EmbeddingFake:
    def __init__(self) -> None:
        self.embedded: list[int] = []

    @property
    def version(self) -> ModelVersion:
        return VERSION

    def embed(self, crops: Sequence[Frame]) -> Matrix:
        self.embedded.append(len(crops))
        return np.stack([np.array([crop.mean(), 1.0, 0.0], dtype=np.float32) for crop in crops])

    def readings_of(self, embeddings: Matrix) -> CropReadings:
        count = len(embeddings)
        probabilities = {
            Feature.BODY_STYLE: np.tile(np.array([0.0, 0.0, 1.0, 0.0, 0.0], dtype=np.float32), (count, 1)),
            Feature.COLOR: np.tile(np.eye(10, dtype=np.float32)[3], (count, 1)),
            Feature.CARGO: np.tile(np.array([0.9, 0.1], dtype=np.float32), (count, 1)),
        }
        return CropReadings(probabilities, embeddings)


def crop(value: int) -> Frame:
    return np.full((6, 6, 3), value, dtype=np.uint8)


def test_the_same_crop_is_embedded_once_and_the_key_depends_on_the_pixels() -> None:
    inner = EmbeddingFake()
    observer = CachedObserver(inner)

    observer.observe([crop(10), crop(20)])
    observer.observe([crop(10), crop(30)])

    assert inner.embedded == [2, 1]
    assert observer.cached == 3
    assert observer.version == VERSION
    assert crop_key(crop(10)) != crop(10)[:3].tobytes()
    assert crop_key(crop(10)) != crop_key(crop(11))


def test_crops_of_the_same_bytes_and_another_shape_have_another_key() -> None:
    assert crop_key(np.zeros((2, 6, 3), dtype=np.uint8)) != crop_key(np.zeros((6, 2, 3), dtype=np.uint8))


def test_the_readings_of_cached_vectors_come_out_in_the_order_of_the_crops() -> None:
    observer = CachedObserver(EmbeddingFake())
    observer.observe([crop(10)])

    readings = observer.observe([crop(20), crop(10)])

    assert readings.embeddings.shape == (2, DIMENSION)
    assert readings.embeddings[0, 0] == 20.0
    assert readings.embeddings[1, 0] == 10.0


def test_another_inner_observer_shares_the_vectors_already_embedded() -> None:
    first, second = EmbeddingFake(), EmbeddingFake()
    observer = CachedObserver(first)
    observer.observe([crop(10)])

    other = observer.using(second)
    other.observe([crop(10)])

    assert second.embedded == []


def lim(**changes: float) -> Limits:
    values: dict[str, float] = {
        "track_close_delay_seconds": 1.0,
        "min_track_frames": 2,
        "border_margin_pixels": 0,
        "min_crop_width_pixels": 10,
        "min_crop_interval_seconds": 0.0,
        "type_confidence": 0.0,
        "body_style_confidence": 0.0,
        "color_confidence": 0.0,
        "cargo_confidence": 0.0,
    }
    values.update(changes)
    return Limits(
        values["track_close_delay_seconds"],
        int(values["min_track_frames"]),
        int(values["border_margin_pixels"]),
        int(values["min_crop_width_pixels"]),
        values["min_crop_interval_seconds"],
        values["type_confidence"],
        values["body_style_confidence"],
        values["color_confidence"],
        values["cargo_confidence"],
    )


def moving_car(width: float) -> TrackedFrames:
    frames: TrackedFrames = []
    for index in range(4):
        found = Detection(BoundingBox(10.0 + index, 10.0, width, 20.0), 0.9, VehicleType.CAR)
        frames.append((TrackedDetection(1, found),))
    return frames


def test_each_variant_of_the_limits_gets_its_own_passages_from_the_same_pass_over_the_video() -> None:
    frames = [np.full((100, 100, 3), index, dtype=np.uint8) for index in range(4)]
    variants = {"narrow": lim(min_crop_width_pixels=10), "wide": lim(min_crop_width_pixels=60)}

    observed = observe_variants(frames, moving_car(40.0), variants, CachedObserver(EmbeddingFake()), 10.0, "cam")

    narrow = observed["narrow"][0].observation
    wide = observed["wide"][0].observation
    assert narrow.features[1].is_observed
    assert wide.features[1].not_observed_reason == NotObservedReason.SMALL_IMAGE
    assert observed["narrow"][0].trace.passage_id == "cam-1-0"


def test_a_variant_with_a_longer_minimum_track_has_no_passage_for_a_short_track() -> None:
    frames = [np.full((100, 100, 3), index, dtype=np.uint8) for index in range(4)]

    observed = observe_variants(
        frames,
        moving_car(40.0),
        {"short": lim(min_track_frames=2), "long": lim(min_track_frames=9)},
        CachedObserver(EmbeddingFake()),
        10.0,
        "cam",
    )

    assert len(observed["short"]) == 1
    assert observed["long"] == []


def vehicle(
    identity: str,
    vehicle_type: str = "car",
    body_style: str | None = "suv",
    color: str | None = "silver",
    cargo: bool = False,
) -> VehicleTruth:
    return VehicleTruth(identity, vehicle_type, body_style, color, cargo, vehicle_type != "car", "other")


def scenario(vehicles: list[VehicleTruth]) -> ScenarioTruth:
    return ScenarioTruth(
        "val01", "rainy", 10, 100, 100, {item.identity: item for item in vehicles}, (FrameTruth({}, ()),)
    )


def passage_with(features: list[ObservedFeature]) -> ObservedPassage:
    trace = PassageTrace("p", {0: Box(0.0, 0.0, 1.0, 1.0)})
    return ObservedPassage(trace, Observation(tuple(features), np.empty((0, 0), dtype=np.float32)))


def full_observation(type_value: VehicleType = VehicleType.CAR) -> list[ObservedFeature]:
    return [
        ObservedFeature.observed(Feature.VEHICLE_TYPE, type_value, 0.9),
        ObservedFeature.observed(Feature.BODY_STYLE, BodyStyle.SUV, 0.8),
        ObservedFeature.observed(Feature.COLOR, Color.SILVER, 0.7),
        ObservedFeature.observed(Feature.CARGO, False, 0.6),
    ]


def match(identity: str | None) -> PassageMatch:
    return PassageMatch("p", identity, 1.0)


def test_a_car_gets_one_reading_for_each_of_the_four_characteristics_with_its_groups() -> None:
    readings = readings_of(scenario([vehicle("a")]), [match("a")], [passage_with(full_observation())])

    assert [(item.feature, item.truth, item.observed) for item in readings] == [
        ("cargo", False, False),
        ("type", "car", "car"),
        ("body_style", "suv", "suv"),
        ("color", "silver", "silver"),
    ]
    assert readings[0].groups == ("rainy", "car")
    assert readings[1].confidence == 0.9


def test_a_large_vehicle_has_no_body_style_reading_and_is_grouped_as_large() -> None:
    truck = vehicle("a", vehicle_type="truck", body_style=None, color=None)

    readings = readings_of(scenario([truck]), [match("a")], [passage_with(full_observation(VehicleType.TRUCK))])

    assert {item.feature for item in readings} == {"cargo", "type"}
    assert readings[0].groups == ("rainy", "large")


def test_a_van_is_not_scored_on_type_and_its_observed_types_are_listed_apart() -> None:
    van = vehicle("a", vehicle_type="van", body_style=None)
    passages = [passage_with(full_observation(VehicleType.CAR))]

    readings = readings_of(scenario([van]), [match("a")], passages)

    assert "type" not in {item.feature for item in readings}
    assert van_types(scenario([van]), [match("a")], passages) == ["car"]


def test_a_passage_without_identity_gives_no_reading() -> None:
    assert readings_of(scenario([vehicle("a")]), [match(None)], [passage_with(full_observation())]) == []


def test_a_characteristic_that_was_not_observed_is_a_reading_without_value() -> None:
    features = [
        ObservedFeature.observed(Feature.VEHICLE_TYPE, VehicleType.CAR, 0.9),
        ObservedFeature.not_observed(Feature.BODY_STYLE, NotObservedReason.SMALL_IMAGE),
        ObservedFeature.not_observed(Feature.COLOR, NotObservedReason.SMALL_IMAGE),
        ObservedFeature.not_observed(Feature.CARGO, NotObservedReason.SMALL_IMAGE),
    ]

    readings = readings_of(scenario([vehicle("a")]), [match("a")], [passage_with(features)])

    by_feature = {item.feature: item for item in readings}
    assert by_feature["color"].observed is None
    assert by_feature["color"].confidence is None
    assert by_feature["type"].observed == "car"
