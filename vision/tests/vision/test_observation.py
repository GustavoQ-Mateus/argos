import pytest
from tests.vision.support import (
    EMBEDDING_SIZE,
    FRAME_WIDTH,
    FakeObserver,
    box,
    limits,
    noisy_frame,
)

from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import BodyStyle, BoundingBox, Color, Feature, NotObservedReason, VehicleType
from argos.vision.domain.observation import observe_track
from argos.vision.domain.tracks import Track, TrackBook

SUPPORTED = {Feature.VEHICLE_TYPE, Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO}
BODY_STYLE_ODDS = [0.1, 0.1, 0.6, 0.1, 0.1]
COLOR_ODDS = [0.05, 0.05, 0.6, 0.1, 0.05, 0.05, 0.03, 0.03, 0.02, 0.02]


def track_of(
    types: tuple[VehicleType, ...] = (VehicleType.CAR,) * 4,
    confidence: float = 0.9,
    where: BoundingBox | None = None,
) -> Track:
    book = TrackBook(limits())
    track: Track | None = None
    for index, vehicle_type in enumerate(types):
        detection = Detection(where or box(), confidence, vehicle_type)
        track = book.add(TrackedDetection(1, detection), index, index * 1.0)
        track.selector.consider(noisy_frame(index), detection.box, index, index * 1.0)
    assert track is not None
    return track


def test_an_observed_track_has_the_four_features_from_the_image_and_the_detector() -> None:
    track = track_of()
    observation = observe_track(track, FakeObserver(), limits())

    by_feature = {observed.feature: observed for observed in observation.features}
    assert by_feature[Feature.VEHICLE_TYPE].value == VehicleType.CAR
    assert by_feature[Feature.BODY_STYLE].value == BodyStyle.WAGON
    assert by_feature[Feature.COLOR].value == Color.BLACK
    assert by_feature[Feature.CARGO].value is True
    assert observation.embeddings.shape == (4, EMBEDDING_SIZE)


def test_every_other_feature_comes_back_as_not_supported_yet() -> None:
    observation = observe_track(track_of(), FakeObserver(), limits())

    others = [observed for observed in observation.features if observed.feature not in SUPPORTED]

    assert len(observation.features) == len(Feature)
    assert len(others) == len(Feature) - len(SUPPORTED)
    assert {observed.not_observed_reason for observed in others} == {NotObservedReason.NOT_SUPPORTED_YET}


def test_an_observed_feature_with_no_regions_is_still_observed() -> None:
    observation = observe_track(track_of(), FakeObserver(), limits())

    observed = [feature for feature in observation.features if feature.is_observed]

    assert len(observed) == len(SUPPORTED)
    assert all(feature.regions == () for feature in observation.features)


def test_the_vehicle_type_is_the_class_of_the_detector_that_appeared_most() -> None:
    track = track_of(types=(VehicleType.TRUCK, VehicleType.CAR, VehicleType.TRUCK, VehicleType.TRUCK))

    observation = observe_track(track, FakeObserver(), limits())

    assert observation.features[0].value == VehicleType.TRUCK


def test_a_vehicle_type_with_a_low_detector_confidence_is_not_observed() -> None:
    track = track_of(confidence=0.3)

    observation = observe_track(track, FakeObserver(), limits(type_confidence=0.5))

    assert observation.features[0].not_observed_reason == NotObservedReason.LOW_CONFIDENCE


def test_a_group_whose_best_value_is_under_its_limit_is_not_observed_for_low_confidence() -> None:
    odds = {Feature.BODY_STYLE: BODY_STYLE_ODDS, Feature.COLOR: COLOR_ODDS, Feature.CARGO: [0.55, 0.45]}
    rules = limits(body_style_confidence=0.7, color_confidence=0.5, cargo_confidence=0.5)

    observation = observe_track(track_of(), FakeObserver(odds), rules)

    by_feature = {observed.feature: observed for observed in observation.features}
    assert by_feature[Feature.BODY_STYLE].not_observed_reason == NotObservedReason.LOW_CONFIDENCE
    assert by_feature[Feature.COLOR].value == Color.GRAY
    assert by_feature[Feature.CARGO].value is True


def test_the_probabilities_are_averaged_over_the_crops() -> None:
    track = track_of()
    observer = FakeObserver()

    observe_track(track, observer, limits())

    assert observer.calls == [4]


def test_a_track_whose_box_always_touches_the_border_has_the_part_out_of_view() -> None:
    track = track_of(where=box(left=FRAME_WIDTH - 50, width=80))
    observer = FakeObserver()

    observation = observe_track(track, observer, limits())

    by_feature = {observed.feature: observed for observed in observation.features}
    for feature in (Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO):
        assert by_feature[feature].not_observed_reason == NotObservedReason.PART_OUT_OF_VIEW
    assert by_feature[Feature.VEHICLE_TYPE].is_observed
    assert observer.calls == []
    assert observation.embeddings.size == 0


def test_a_track_whose_box_is_always_narrow_has_a_small_image() -> None:
    track = track_of(where=box(width=20))

    observation = observe_track(track, FakeObserver(), limits(min_crop_width_pixels=40))

    by_feature = {observed.feature: observed for observed in observation.features}
    assert by_feature[Feature.COLOR].not_observed_reason == NotObservedReason.SMALL_IMAGE
    assert by_feature[Feature.CARGO].not_observed_reason == NotObservedReason.SMALL_IMAGE


@pytest.mark.parametrize("feature", [Feature.LICENSE_PLATE, Feature.DAMAGE, Feature.WHEELS])
def test_a_feature_of_the_plan_for_later_never_becomes_observed(feature: Feature) -> None:
    observation = observe_track(track_of(), FakeObserver(), limits())

    observed = next(item for item in observation.features if item.feature == feature)

    assert observed.not_observed_reason == NotObservedReason.NOT_SUPPORTED_YET
