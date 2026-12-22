import pytest

from argos.vision import Color, Feature, NotObservedReason, ObservedFeature, Passage


def test_an_observed_feature_has_a_value_and_a_confidence_and_no_reason() -> None:
    feature = ObservedFeature.observed(Feature.COLOR, Color.GRAY, 0.8)

    assert feature.value == Color.GRAY
    assert feature.not_observed_reason is None
    assert feature.regions == ()


def test_a_feature_without_regions_is_still_observed() -> None:
    feature = ObservedFeature.observed(Feature.CARGO, False, 0.8)

    assert feature.is_observed
    assert feature.regions == ()


def test_a_not_observed_feature_has_a_reason_and_no_value() -> None:
    feature = ObservedFeature.not_observed(Feature.COLOR, NotObservedReason.SMALL_IMAGE)

    assert not feature.is_observed
    assert feature.value is None
    assert feature.confidence is None


@pytest.mark.parametrize("confidence", [-0.1, 1.1])
def test_a_confidence_outside_zero_to_one_is_refused(confidence: float) -> None:
    with pytest.raises(ValueError, match="confidence"):
        ObservedFeature.observed(Feature.COLOR, Color.GRAY, confidence)


def test_a_passage_gives_the_feature_it_observed_or_nothing() -> None:
    color = ObservedFeature.observed(Feature.COLOR, Color.GRAY, 0.8)
    passage = Passage("p1", "camera-0", "track-1", 0.0, 4.0, (), (color,))

    assert passage.feature(Feature.COLOR) is color
    assert passage.feature(Feature.CARGO) is None


def test_a_passage_that_ends_before_it_starts_is_refused() -> None:
    with pytest.raises(ValueError, match="end"):
        Passage("p1", "camera-0", "track-1", 4.0, 1.0, (), ())


def test_a_passage_with_the_same_feature_twice_is_refused() -> None:
    color = ObservedFeature.observed(Feature.COLOR, Color.GRAY, 0.8)

    with pytest.raises(ValueError, match="twice"):
        Passage("p1", "camera-0", "track-1", 0.0, 4.0, (), (color, color))
