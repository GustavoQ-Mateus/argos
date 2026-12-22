import pytest

from argos.evaluation.domain.validation.characteristic_scores import Reading
from argos.evaluation.domain.validation.group_scores import ALL, DAY, NIGHT, scores_by_group, truth_counts


def reading(feature: str, truth: str | bool, observed: str | bool | None, *groups: str) -> Reading:
    return Reading(feature, truth, observed, groups)


READINGS = [
    reading("color", "red", "red", "sunny", "car"),
    reading("color", "red", "blue", "sunny", "car"),
    reading("color", "red", None, NIGHT, "car"),
    reading("color", "blue", "blue", NIGHT, "large"),
    reading("cargo", True, True, "sunny", "car"),
    reading("cargo", False, False, "sunny", "car"),
    reading("cargo", False, True, "sunny", "car"),
    reading("cargo", False, False, "sunny", "car"),
]


def test_every_feature_gets_the_whole_the_day_and_each_group() -> None:
    scores = scores_by_group(READINGS, balanced=["cargo"])

    assert set(scores["color"]) == {ALL, DAY, "sunny", NIGHT, "car", "large"}
    assert scores["color"][ALL].count == 4
    assert scores["color"][DAY].count == 2
    assert scores["color"][NIGHT].count == 2


def test_the_accuracy_counts_only_what_was_observed_and_the_not_observed_rate_apart() -> None:
    color = scores_by_group(READINGS, balanced=[])["color"][ALL]

    assert color.accuracy == pytest.approx(2 / 3)
    assert color.not_observed_rate == pytest.approx(1 / 4)


def test_the_balanced_features_average_the_two_truths_and_keep_the_plain_accuracy_beside() -> None:
    cargo = scores_by_group(READINGS, balanced=["cargo"])["cargo"][ALL]

    assert cargo.accuracy == pytest.approx((1.0 + 2 / 3) / 2)
    assert cargo.accuracy_when_observed == pytest.approx(3 / 4)


def test_a_group_without_readings_scores_zero_and_no_readings_give_no_scores() -> None:
    scores = scores_by_group([reading("color", "red", "red", NIGHT)], balanced=[])["color"]

    assert scores[DAY].count == 0
    assert scores[DAY].accuracy == 0.0
    assert scores_by_group([], balanced=[]) == {}


def test_the_counts_by_truth_list_correct_and_wrong() -> None:
    assert truth_counts(READINGS, "color") == {"blue": (1, 0), "red": (1, 1)}
