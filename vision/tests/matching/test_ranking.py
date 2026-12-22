import pytest

from argos.matching.domain.comparison import Outcome, compare
from argos.matching.domain.query import LicensePlate, RequestedFeatures
from argos.matching.domain.ranking import rank
from argos.vision import BodyStyle, Color, Feature, NotObservedReason, ObservedFeature, Passage, VehicleType

WANTED = RequestedFeatures(body_style=BodyStyle.SUV, color=Color.GRAY, roof_cargo=True)


def seen(feature: Feature, value: object, confidence: float = 0.9) -> ObservedFeature:
    assert isinstance(value, VehicleType | BodyStyle | Color | bool | str)
    return ObservedFeature.observed(feature, value, confidence)


def unseen(feature: Feature, reason: NotObservedReason) -> ObservedFeature:
    return ObservedFeature.not_observed(feature, reason)


def passage(name: str, *features: ObservedFeature, start: float = 0.0) -> Passage:
    return Passage(name, "camera-0", f"track-{name}", start, start + 5.0, (), features)


def car(name: str, body: BodyStyle, color: Color, cargo: bool, start: float = 0.0) -> Passage:
    return passage(
        name,
        seen(Feature.VEHICLE_TYPE, VehicleType.CAR),
        seen(Feature.BODY_STYLE, body),
        seen(Feature.COLOR, color),
        seen(Feature.CARGO, cargo),
        start=start,
    )


def outcomes(requested: RequestedFeatures, observed: Passage) -> dict[Feature, Outcome]:
    return {comparison.feature: comparison.outcome for comparison in compare(requested, observed)}


def test_every_requested_feature_is_matched_mismatched_or_not_observed() -> None:
    observed = passage(
        "p",
        seen(Feature.BODY_STYLE, BodyStyle.SUV),
        seen(Feature.COLOR, Color.WHITE),
        unseen(Feature.CARGO, NotObservedReason.PART_OUT_OF_VIEW),
    )

    assert outcomes(WANTED, observed) == {
        Feature.BODY_STYLE: Outcome.MATCHED,
        Feature.COLOR: Outcome.MISMATCHED,
        Feature.CARGO: Outcome.NOT_OBSERVED,
    }


def test_a_matched_comparison_carries_the_confidence_of_the_observation() -> None:
    observed = passage("p", seen(Feature.COLOR, Color.GRAY, 0.73))

    (comparison,) = compare(RequestedFeatures(color=Color.GRAY), observed)

    assert comparison.confidence == pytest.approx(0.73)
    assert comparison.observed_value == Color.GRAY


def test_a_feature_the_passage_does_not_have_is_not_observed_with_low_confidence() -> None:
    (comparison,) = compare(RequestedFeatures(color=Color.GRAY), passage("p"))

    assert comparison.outcome == Outcome.NOT_OBSERVED
    assert comparison.not_observed_reason == NotObservedReason.LOW_CONFIDENCE
    assert comparison.confidence is None


def test_the_reason_given_by_the_vision_is_kept() -> None:
    observed = passage("p", unseen(Feature.COLOR, NotObservedReason.SMALL_IMAGE))

    (comparison,) = compare(RequestedFeatures(color=Color.GRAY), observed)

    assert comparison.not_observed_reason == NotObservedReason.SMALL_IMAGE


@pytest.mark.parametrize("feature", [Feature.DAMAGE, Feature.WHEELS, Feature.STICKER])
def test_a_feature_without_support_yet_is_not_observed_with_that_reason(feature: Feature) -> None:
    requested = RequestedFeatures(unsupported=frozenset({feature}))

    (comparison,) = compare(requested, car("p", BodyStyle.SUV, Color.GRAY, True))

    assert comparison.outcome == Outcome.NOT_OBSERVED
    assert comparison.not_observed_reason == NotObservedReason.NOT_SUPPORTED_YET


def test_a_requested_plate_is_not_observed_because_it_is_not_supported_yet() -> None:
    requested = RequestedFeatures(license_plate=LicensePlate("SIM0A00"))

    (comparison,) = compare(requested, car("p", BodyStyle.SUV, Color.GRAY, True))

    assert comparison.feature == Feature.LICENSE_PLATE
    assert comparison.not_observed_reason == NotObservedReason.NOT_SUPPORTED_YET


def test_a_vehicle_seen_as_a_truck_does_not_have_the_requested_body_style() -> None:
    truck = passage("p", seen(Feature.VEHICLE_TYPE, VehicleType.TRUCK, 0.8))

    (comparison,) = compare(RequestedFeatures(body_style=BodyStyle.SUV), truck)

    assert comparison.outcome == Outcome.MISMATCHED
    assert comparison.confidence == pytest.approx(0.8)


@pytest.mark.parametrize("wanted", [VehicleType.VAN, VehicleType.UTILITY])
def test_a_type_the_detector_does_not_separate_yet_is_not_observed_and_never_a_mismatch(wanted: VehicleType) -> None:
    requested = RequestedFeatures(vehicle_type=wanted)

    (comparison,) = compare(requested, car("p", BodyStyle.SUV, Color.GRAY, True))

    assert comparison.feature == Feature.VEHICLE_TYPE
    assert comparison.outcome == Outcome.NOT_OBSERVED
    assert comparison.not_observed_reason == NotObservedReason.NOT_SUPPORTED_YET


@pytest.mark.parametrize(
    ("wanted", "outcome"), [(VehicleType.CAR, Outcome.MATCHED), (VehicleType.TRUCK, Outcome.MISMATCHED)]
)
def test_a_type_the_detector_separates_is_still_compared(wanted: VehicleType, outcome: Outcome) -> None:
    requested = RequestedFeatures(vehicle_type=wanted)

    assert outcomes(requested, car("p", BodyStyle.SUV, Color.GRAY, True)) == {Feature.VEHICLE_TYPE: outcome}


def test_the_vehicle_with_all_three_features_comes_first() -> None:
    lookalikes = [
        car("same color no cargo", BodyStyle.SUV, Color.GRAY, False),
        car("other color with cargo", BodyStyle.SUV, Color.RED, True),
        car("same color not suv", BodyStyle.HATCHBACK, Color.GRAY, True),
        car("wanted", BodyStyle.SUV, Color.GRAY, True),
    ]

    candidates = rank(WANTED, lookalikes)

    assert candidates[0].passage.passage_id == "wanted"
    assert [candidate.position for candidate in candidates] == [1, 2, 3, 4]


def test_a_feature_not_observed_does_not_count_against_the_candidate() -> None:
    hidden_roof = passage(
        "hidden roof",
        seen(Feature.BODY_STYLE, BodyStyle.SUV),
        seen(Feature.COLOR, Color.GRAY),
        unseen(Feature.CARGO, NotObservedReason.PART_OUT_OF_VIEW),
    )
    empty_roof = car("empty roof", BodyStyle.SUV, Color.GRAY, False)

    candidates = rank(WANTED, [empty_roof, hidden_roof])

    assert [candidate.passage.passage_id for candidate in candidates] == ["hidden roof", "empty roof"]


def test_text_similarity_only_breaks_ties() -> None:
    first = car("first", BodyStyle.SUV, Color.GRAY, True)
    second = car("second", BodyStyle.SUV, Color.GRAY, True)
    wrong = car("wrong", BodyStyle.SUV, Color.RED, True)

    candidates = rank(WANTED, [first, second, wrong], {"first": 0.1, "second": 0.2, "wrong": 0.99})

    assert [candidate.passage.passage_id for candidate in candidates] == ["second", "first", "wrong"]
    assert candidates[0].similarity == pytest.approx(0.2)


def test_a_full_tie_is_ordered_by_the_start_of_the_passage_and_then_by_its_name() -> None:
    late = car("a", BodyStyle.SUV, Color.GRAY, True, start=9.0)
    early = car("z", BodyStyle.SUV, Color.GRAY, True, start=1.0)
    also_early = car("b", BodyStyle.SUV, Color.GRAY, True, start=1.0)

    candidates = rank(WANTED, [late, early, also_early])

    assert [candidate.passage.passage_id for candidate in candidates] == ["b", "z", "a"]


def test_the_candidate_confidence_is_the_share_of_the_request_that_was_confirmed() -> None:
    observed = passage(
        "p",
        seen(Feature.BODY_STYLE, BodyStyle.SUV, 0.9),
        seen(Feature.COLOR, Color.GRAY, 0.6),
        unseen(Feature.CARGO, NotObservedReason.PART_OUT_OF_VIEW),
    )

    (candidate,) = rank(WANTED, [observed])

    assert candidate.confidence == pytest.approx((0.9 + 0.6) / 3)


def test_a_query_without_known_features_is_ordered_by_similarity_alone() -> None:
    passages = [car("low", BodyStyle.SUV, Color.GRAY, True), car("high", BodyStyle.SEDAN, Color.RED, False)]

    candidates = rank(RequestedFeatures(), passages, {"low": 0.1, "high": 0.8})

    assert [candidate.passage.passage_id for candidate in candidates] == ["high", "low"]
    assert candidates[0].comparisons == ()
    assert candidates[0].confidence == 0.0
