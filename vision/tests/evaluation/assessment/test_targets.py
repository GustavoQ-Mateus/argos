from dataclasses import replace
from typing import Any

import pytest

from argos.evaluation.assessment.measures import FeatureRates, Measures, SearchCounts
from argos.evaluation.assessment.targets import Performance, TargetRow, search_beats_references, target_rows

GOOD_RATES = FeatureRates(accuracy=0.9, not_observed_rate=0.1, observed=90, total=100)
GOOD_PERFORMANCE = Performance(frames_per_second=12.0, peak_memory_gigabytes=6.5, search_p95_seconds=0.4)


def counts(first: int, top_five: int) -> SearchCounts:
    return SearchCounts(first, top_five, 20)


def measures(**changes: Any) -> Measures:
    search = {
        language: {
            "search": counts(17, 19),
            "features_only": counts(12, 18),
            "text_only": counts(9, 15),
        }
        for language in ("pt-BR", "en")
    }
    values: dict[str, Any] = {
        "scenarios": 20,
        "counted_vehicles": 200,
        "small_boxes": 10,
        "detection_ap50": 0.95,
        "hota": 0.8,
        "identity_switches": 3,
        "fragmentations": 2,
        "passages_with_identity": 100,
        "passages_without_identity": 5,
        "bad_passage_rate": 0.05,
        "features": dict.fromkeys(("type", "body_style", "color", "cargo"), GOOD_RATES),
        "groups": {},
        "vans": {},
        "search": search,
    }
    values.update(changes)
    return Measures(**values)


def row(rows: tuple[TargetRow, ...], name: str, language: str | None = None) -> TargetRow:
    return next(item for item in rows if item.name == name and item.language == language)


def test_every_target_of_the_spec_has_a_row_and_all_are_met_by_a_good_result() -> None:
    rows = target_rows(measures(), GOOD_PERFORMANCE)

    assert {item.name for item in rows} == {
        "search_first",
        "search_top_five",
        "detection_ap50",
        "tracking_hota",
        "bad_passages",
        "body_style_accuracy",
        "color_accuracy",
        "cargo_accuracy",
        "type_not_observed",
        "body_style_not_observed",
        "color_not_observed",
        "cargo_not_observed",
        "frames_per_second",
        "peak_memory_gigabytes",
        "search_p95_seconds",
    }
    assert len([item for item in rows if item.language is not None]) == 4
    assert all(item.met for item in rows)


@pytest.mark.parametrize(
    ("name", "changes"),
    [
        ("detection_ap50", {"detection_ap50": 0.899}),
        ("tracking_hota", {"hota": 0.699}),
        ("bad_passages", {"bad_passage_rate": 0.101}),
    ],
)
def test_a_measure_just_under_its_target_is_not_met(name: str, changes: dict[str, Any]) -> None:
    rows = target_rows(measures(**changes), GOOD_PERFORMANCE)

    assert not row(rows, name).met
    assert sum(not item.met for item in rows) == 1


def test_the_targets_are_met_exactly_at_their_limits() -> None:
    edge = FeatureRates(accuracy=0.85, not_observed_rate=0.2, observed=80, total=100)
    search = {
        language: {"search": counts(16, 19), "features_only": counts(1, 1), "text_only": counts(1, 1)}
        for language in ("pt-BR", "en")
    }
    exact = measures(
        detection_ap50=0.9,
        hota=0.7,
        bad_passage_rate=0.1,
        features=dict.fromkeys(("type", "body_style", "color", "cargo"), edge),
        search=search,
    )

    rows = target_rows(exact, Performance(10.0, 7.0, 2.0))

    assert all(item.met for item in rows)


def test_each_language_is_judged_on_its_own() -> None:
    weak = {"search": counts(15, 19), "features_only": counts(1, 1), "text_only": counts(1, 1)}
    strong = {"search": counts(18, 20), "features_only": counts(1, 1), "text_only": counts(1, 1)}

    rows = target_rows(measures(search={"pt-BR": weak, "en": strong}), GOOD_PERFORMANCE)

    assert not row(rows, "search_first", "pt-BR").met
    assert row(rows, "search_first", "en").met
    assert row(rows, "search_top_five", "pt-BR").met


def test_a_target_that_the_run_could_not_measure_yet_is_left_without_a_value() -> None:
    rows = target_rows(measures(), None)

    for name in ("frames_per_second", "peak_memory_gigabytes", "search_p95_seconds"):
        assert row(rows, name).measured is None
        assert not row(rows, name).met


def test_only_twenty_scenarios_can_be_judged_against_the_counts_of_the_spec() -> None:
    with pytest.raises(ValueError, match="20"):
        target_rows(replace(measures(), scenarios=19), GOOD_PERFORMANCE)


def test_the_search_must_put_the_target_first_in_more_scenarios_than_each_reference() -> None:
    assert search_beats_references(measures()) == {"pt-BR": True, "en": True}


def test_a_tie_with_a_reference_is_not_a_win() -> None:
    search = {
        "pt-BR": {"search": counts(12, 19), "features_only": counts(12, 19), "text_only": counts(3, 10)},
        "en": {"search": counts(12, 19), "features_only": counts(3, 10), "text_only": counts(12, 19)},
    }

    assert search_beats_references(measures(search=search)) == {"pt-BR": False, "en": False}
