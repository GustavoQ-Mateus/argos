import pytest

from argos.evaluation.domain.validation.characteristic_scores import (
    Reading,
    confidence_curve,
    hit_share,
    score_feature,
    thresholded,
)


def reading(feature: str, truth: str | bool, observed: str | bool | None, group: str = "all") -> Reading:
    return Reading(feature=feature, truth=truth, observed=observed, groups=(group,))


def test_the_accuracy_counts_only_what_was_observed() -> None:
    readings = [
        reading("color", "red", "red"),
        reading("color", "red", "blue"),
        reading("color", "white", None),
        reading("color", "black", "black"),
    ]

    score = score_feature(readings, "color")

    assert score.correct == 2
    assert score.wrong == 1
    assert score.not_observed == 1
    assert score.accuracy_when_observed == pytest.approx(2 / 3)
    assert score.not_observed_rate == pytest.approx(1 / 4)


def test_other_features_do_not_enter_the_score() -> None:
    readings = [reading("color", "red", "red"), reading("body_style", "suv", "sedan")]

    score = score_feature(readings, "color")

    assert score.correct == 1
    assert score.wrong == 0


def test_a_group_filters_the_readings() -> None:
    readings = [
        reading("cargo", True, True, "car"),
        reading("cargo", True, False, "large"),
    ]

    assert score_feature(readings, "cargo", group="car").accuracy_when_observed == 1.0
    assert score_feature(readings, "cargo", group="large").accuracy_when_observed == 0.0


def test_the_balanced_accuracy_averages_the_accuracy_with_and_without_the_truth() -> None:
    readings = [reading("cargo", True, True)] * 1 + [reading("cargo", False, False)] * 3
    readings += [reading("cargo", False, True)]

    score = score_feature(readings, "cargo")

    assert score.accuracy_when_observed == pytest.approx(4 / 5)
    assert score.balanced_accuracy == pytest.approx((1.0 + 3 / 4) / 2)


def test_the_balanced_accuracy_uses_the_only_truth_present_when_the_other_is_absent() -> None:
    readings = [reading("cargo", True, True), reading("cargo", True, False)]

    assert score_feature(readings, "cargo").balanced_accuracy == pytest.approx(0.5)


def test_a_feature_without_observed_readings_has_zero_accuracy_and_full_not_observed() -> None:
    score = score_feature([reading("color", "red", None)], "color")

    assert score.accuracy_when_observed == 0.0
    assert score.balanced_accuracy == 0.0
    assert score.not_observed_rate == 1.0


def test_a_feature_without_readings_has_zero_rates() -> None:
    score = score_feature([], "color")

    assert score.accuracy_when_observed == 0.0
    assert score.not_observed_rate == 0.0


def test_the_hit_share_counts_a_missing_reading_as_wrong() -> None:
    readings = [
        reading("color", "red", "red"),
        reading("color", "red", None),
        reading("body_style", "suv", "sedan"),
        reading("body_style", "suv", "suv"),
    ]

    assert hit_share(readings) == pytest.approx(2 / 4)


def test_the_hit_share_of_nothing_is_zero() -> None:
    assert hit_share([]) == 0.0


def confident(feature: str, truth: str | bool, observed: str | bool | None, confidence: float | None) -> Reading:
    return Reading(feature=feature, truth=truth, observed=observed, confidence=confidence)


def test_a_reading_below_the_threshold_becomes_not_observed() -> None:
    readings = [confident("color", "red", "red", 0.9), confident("color", "red", "blue", 0.4)]

    kept = thresholded(readings, 0.5)

    assert [reading.observed for reading in kept] == ["red", None]


def test_a_reading_exactly_at_the_threshold_stays() -> None:
    assert thresholded([confident("color", "red", "red", 0.5)], 0.5)[0].observed == "red"


def test_a_reading_that_was_never_observed_has_no_confidence_to_compare() -> None:
    assert thresholded([confident("color", "red", None, None)], 0.9)[0].observed is None


def test_the_curve_trades_not_observed_for_accuracy_as_the_threshold_rises() -> None:
    readings = [
        confident("color", "red", "red", 0.95),
        confident("color", "red", "red", 0.7),
        confident("color", "red", "blue", 0.45),
        confident("color", "red", "blue", 0.35),
    ]

    curve = confidence_curve(readings, "color", [0.3, 0.5, 0.9])

    assert [point.value for point in curve] == [0.3, 0.5, 0.9]
    assert [point.accuracy_when_observed for point in curve] == pytest.approx([0.5, 1.0, 1.0])
    assert [point.not_observed_rate for point in curve] == pytest.approx([0.0, 0.5, 0.75])


def test_the_curve_of_the_cargo_uses_the_balanced_accuracy() -> None:
    readings = [confident("cargo", True, True, 0.9)] + [confident("cargo", False, False, 0.9)] * 3
    readings.append(confident("cargo", False, True, 0.9))

    curve = confidence_curve(readings, "cargo", [0.5], balanced=True)

    assert curve[0].accuracy_when_observed == pytest.approx((1.0 + 3 / 4) / 2)
