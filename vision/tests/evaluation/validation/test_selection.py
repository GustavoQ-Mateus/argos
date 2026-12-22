import json
from collections.abc import Callable
from pathlib import Path
from typing import Never

import pytest

from argos.evaluation.domain.validation.selection import (
    CONFIDENCE_GRID,
    MAXIMUM_NOT_OBSERVED,
    MAXIMUM_PRECISION_LOSS,
    TARGET_ACCURACY,
    TIE_MARGIN,
    ConfidencePoint,
    CropResult,
    DetectorResult,
    FormationResult,
    NoEligibleCandidateError,
    PhraseResult,
    PrecisionResult,
    TrackerResult,
    choose_confidence,
    choose_crops,
    choose_detector,
    choose_formation,
    choose_phrases,
    choose_precision,
    choose_tracker,
)

PLAN = Path(__file__).resolve().parents[3] / "validation-plan.json"
MINIMUM_FPS = 10.0
MAXIMUM_MEMORY = 7.0


def detector(
    size: str,
    average_precision: float,
    hota: float = 0.7,
    fps: float = 30.0,
    memory: float = 2.0,
    precision: str = "fp32",
) -> DetectorResult:
    return DetectorResult(size, precision, average_precision, hota, fps, memory)


def choose(candidates: list[DetectorResult]) -> DetectorResult:
    return choose_detector(candidates, MINIMUM_FPS, MAXIMUM_MEMORY)


def test_the_detector_with_the_highest_precision_wins_when_the_gap_is_large() -> None:
    chosen = choose([detector("nano", 0.80), detector("small", 0.85, fps=20), detector("medium", 0.90, fps=12)])

    assert chosen.size == "medium"


def test_a_detector_below_the_speed_floor_is_out_even_when_it_is_the_most_precise() -> None:
    chosen = choose([detector("small", 0.85, fps=20), detector("medium", 0.95, fps=9.9)])

    assert chosen.size == "small"


def test_a_detector_above_the_memory_ceiling_is_out() -> None:
    chosen = choose([detector("small", 0.85), detector("medium", 0.95, memory=7.1)])

    assert chosen.size == "small"


def test_the_exact_speed_and_memory_limits_are_still_allowed() -> None:
    chosen = choose([detector("medium", 0.95, fps=MINIMUM_FPS, memory=MAXIMUM_MEMORY)])

    assert chosen.size == "medium"


def test_a_precision_gap_inside_the_margin_is_a_tie_decided_by_tracking_quality() -> None:
    chosen = choose([detector("small", 0.905, hota=0.60), detector("medium", 0.900, hota=0.72)])

    assert chosen.size == "medium"


def test_a_tie_on_both_quality_measures_goes_to_the_faster_detector() -> None:
    chosen = choose([detector("medium", 0.90, fps=12), detector("small", 0.905, fps=25)])

    assert chosen.size == "small"


def test_a_tie_in_speed_goes_to_the_one_with_less_memory() -> None:
    chosen = choose([detector("medium", 0.90, memory=4.0), detector("small", 0.90, memory=2.5)])

    assert chosen.size == "small"


def test_a_gap_exactly_at_the_margin_is_still_a_tie() -> None:
    chosen = choose([detector("medium", 0.90, fps=12), detector("small", 0.89, fps=25)])

    assert chosen.size == "small"


def test_without_any_eligible_detector_the_choice_is_refused() -> None:
    with pytest.raises(NoEligibleCandidateError):
        choose([detector("medium", 0.95, fps=1.0)])


def test_fp16_is_accepted_when_the_precision_loss_is_inside_the_tolerance() -> None:
    reference = PrecisionResult("fp32", 0.900)
    candidate = PrecisionResult("fp16", 0.896)

    assert choose_precision(reference, candidate) == "fp16"


def test_fp16_is_accepted_at_exactly_the_tolerance() -> None:
    assert choose_precision(PrecisionResult("fp32", 0.900), PrecisionResult("fp16", 0.895)) == "fp16"


def test_fp16_is_refused_when_the_precision_loss_is_larger_than_the_tolerance() -> None:
    assert choose_precision(PrecisionResult("fp32", 0.900), PrecisionResult("fp16", 0.894)) == "fp32"


def test_fp16_is_refused_when_one_characteristic_gets_worse() -> None:
    reference = PrecisionResult("fp32", 0.90, {"color": 0.90, "cargo": 0.80})
    candidate = PrecisionResult("fp16", 0.90, {"color": 0.91, "cargo": 0.79})

    assert choose_precision(reference, candidate) == "fp32"


def test_fp16_is_accepted_when_every_characteristic_is_equal_or_better() -> None:
    reference = PrecisionResult("fp32", 0.90, {"color": 0.90, "cargo": 0.80})
    candidate = PrecisionResult("fp16", 0.90, {"color": 0.91, "cargo": 0.80})

    assert choose_precision(reference, candidate) == "fp16"


def test_the_tracker_with_the_highest_hota_wins() -> None:
    chosen = choose_tracker([TrackerResult("ocsort", 0.70, 0.1, 5), TrackerResult("bytetrack", 0.75, 0.2, 9)])

    assert chosen.name == "bytetrack"


def test_a_hota_tie_goes_to_the_tracker_with_fewer_bad_passages() -> None:
    chosen = choose_tracker([TrackerResult("ocsort", 0.705, 0.10, 9), TrackerResult("bytetrack", 0.700, 0.05, 9)])

    assert chosen.name == "bytetrack"


def test_a_tie_in_bad_passages_goes_to_fewer_identity_switches() -> None:
    chosen = choose_tracker([TrackerResult("ocsort", 0.70, 0.05, 9), TrackerResult("bytetrack", 0.70, 0.05, 4)])

    assert chosen.name == "bytetrack"


def test_a_full_tie_between_trackers_is_decided_by_name() -> None:
    chosen = choose_tracker([TrackerResult("ocsort", 0.70, 0.05, 4), TrackerResult("bytetrack", 0.70, 0.05, 4)])

    assert chosen.name == "bytetrack"


def test_the_formation_with_the_lowest_bad_rate_wins() -> None:
    chosen = choose_formation([FormationResult(1.0, 3, 0.10, 20), FormationResult(2.0, 5, 0.05, 18)])

    assert (chosen.close_delay_seconds, chosen.min_frames) == (2.0, 5)


def test_a_tie_in_the_bad_rate_goes_to_more_passages_with_identity() -> None:
    chosen = choose_formation([FormationResult(1.0, 3, 0.05, 18), FormationResult(2.0, 5, 0.05, 20)])

    assert (chosen.close_delay_seconds, chosen.min_frames) == (2.0, 5)


def test_a_full_tie_in_the_formation_goes_to_the_first_in_the_grid() -> None:
    chosen = choose_formation([FormationResult(0.5, 3, 0.05, 20), FormationResult(1.0, 5, 0.05, 20)])

    assert (chosen.close_delay_seconds, chosen.min_frames) == (0.5, 3)


def test_the_crop_limits_with_the_best_hit_share_win() -> None:
    chosen = choose_crops([CropResult(0, 32, 0.2, 0.70), CropResult(8, 48, 0.5, 0.80)])

    assert (chosen.border_margin_pixels, chosen.min_crop_width_pixels) == (8, 48)


def test_a_crop_tie_goes_to_the_larger_values() -> None:
    chosen = choose_crops([CropResult(0, 32, 0.2, 0.795), CropResult(8, 48, 0.5, 0.80), CropResult(8, 64, 0.2, 0.80)])

    assert (chosen.border_margin_pixels, chosen.min_crop_width_pixels, chosen.min_crop_interval_seconds) == (8, 64, 0.2)


def test_the_numbers_of_the_rules_are_the_ones_written_in_the_plan() -> None:
    plan = json.loads(PLAN.read_text(encoding="utf-8"))["selection"]

    assert plan["eliminatory"]["minimum_frames_per_second"] == MINIMUM_FPS
    assert plan["eliminatory"]["maximum_peak_video_memory_gigabytes"] == MAXIMUM_MEMORY
    assert plan["detector"]["tie_margin"] == TIE_MARGIN
    assert plan["tracker"]["tie_margin"] == TIE_MARGIN
    assert plan["crop_limits"]["tie_margin"] == TIE_MARGIN
    assert plan["confidence_limits"]["rule"].startswith("lowest value with accuracy when observed of at least 0.85")
    assert TARGET_ACCURACY == 0.85
    assert MAXIMUM_NOT_OBSERVED == 0.2
    assert MAXIMUM_PRECISION_LOSS == 0.005
    assert plan["confidence_limits"]["grid"] == list(CONFIDENCE_GRID)


def test_the_phrases_with_the_highest_accuracy_win() -> None:
    chosen = choose_phrases([PhraseResult(0, 0.80), PhraseResult(1, 0.85)])

    assert chosen.candidate == 1


def test_a_phrase_tie_keeps_the_current_phrases() -> None:
    chosen = choose_phrases([PhraseResult(1, 0.85), PhraseResult(0, 0.85)])

    assert chosen.candidate == 0


def point(value: float, accuracy: float, not_observed: float) -> ConfidencePoint:
    return ConfidencePoint(value, accuracy, not_observed)


def test_the_lowest_confidence_that_meets_both_targets_is_chosen() -> None:
    curve = [point(0.3, 0.80, 0.05), point(0.4, 0.86, 0.10), point(0.5, 0.90, 0.15), point(0.6, 0.95, 0.30)]

    chosen = choose_confidence(curve)

    assert chosen.value == 0.4
    assert chosen.target_reached is True


def test_the_targets_are_met_at_exactly_their_values() -> None:
    chosen = choose_confidence([point(0.5, 0.85, 0.20)])

    assert chosen.value == 0.5
    assert chosen.target_reached is True


def test_without_a_value_meeting_the_accuracy_the_best_accuracy_with_few_not_observed_wins() -> None:
    curve = [point(0.3, 0.70, 0.05), point(0.4, 0.80, 0.15), point(0.5, 0.84, 0.19), point(0.6, 0.90, 0.40)]

    chosen = choose_confidence(curve)

    assert chosen.value == 0.5
    assert chosen.target_reached is False


def test_a_tie_in_the_fallback_accuracy_goes_to_the_lowest_value() -> None:
    chosen = choose_confidence([point(0.4, 0.80, 0.10), point(0.5, 0.80, 0.10)])

    assert chosen.value == 0.4


def test_when_every_value_leaves_too_much_not_observed_the_lowest_value_is_chosen_and_flagged() -> None:
    chosen = choose_confidence([point(0.3, 0.90, 0.30), point(0.4, 0.95, 0.50)])

    assert chosen.value == 0.3
    assert chosen.target_reached is False
    assert chosen.not_observed_within_target is False


def test_a_curve_without_values_is_refused() -> None:
    with pytest.raises(NoEligibleCandidateError):
        choose_confidence([])


@pytest.mark.parametrize("choose_without_results", [choose_tracker, choose_formation, choose_crops, choose_phrases])
def test_choosing_among_no_results_is_refused(choose_without_results: Callable[[list[Never]], object]) -> None:
    with pytest.raises(NoEligibleCandidateError):
        choose_without_results([])
