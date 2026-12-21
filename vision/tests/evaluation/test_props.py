import pytest

from argos.evaluation.probe.props import choose_prop

CANDIDATES = ("case", "box", "bag")


def test_first_candidate_tall_enough_is_chosen() -> None:
    heights = {"case": 0.1, "box": 0.4, "bag": 0.5}

    assert choose_prop(heights, CANDIDATES, 0.2) == "box"


def test_tallest_candidate_is_chosen_when_none_reaches_the_minimum() -> None:
    heights = {"case": 0.05, "box": 0.08, "bag": 0.02}

    assert choose_prop(heights, CANDIDATES, 0.2) == "box"


def test_candidates_that_could_not_be_measured_are_ignored() -> None:
    assert choose_prop({"bag": 0.3}, CANDIDATES, 0.2) == "bag"


def test_error_when_no_candidate_could_be_measured() -> None:
    with pytest.raises(ValueError, match="none of the candidate props"):
        choose_prop({}, CANDIDATES, 0.2)
