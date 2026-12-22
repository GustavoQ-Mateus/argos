import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.detection_metrics import DetectionFrame, ScoredBox, average_precision

FIRST = Box(0, 0, 100, 100)
SECOND = Box(300, 0, 100, 100)
FAR = Box(800, 800, 50, 50)
RECALL_POINTS = 101


def frame(
    truths: tuple[Box, ...],
    detections: tuple[ScoredBox, ...],
    ignored: tuple[Box, ...] = (),
) -> DetectionFrame:
    return DetectionFrame(truths=truths, ignored=ignored, detections=detections)


def test_every_truth_found_before_any_mistake_gives_a_perfect_score() -> None:
    frames = [frame((FIRST, SECOND), (ScoredBox(FIRST, 0.9), ScoredBox(SECOND, 0.8), ScoredBox(FAR, 0.7)))]

    assert average_precision(frames) == pytest.approx(1.0)


def test_a_mistake_ranked_first_lowers_the_precision_to_two_thirds() -> None:
    frames = [frame((FIRST, SECOND), (ScoredBox(FAR, 0.9), ScoredBox(FIRST, 0.8), ScoredBox(SECOND, 0.7)))]

    assert average_precision(frames) == pytest.approx(2 / 3)


def test_finding_half_of_the_truths_covers_half_of_the_recall_points() -> None:
    frames = [frame((FIRST, SECOND), (ScoredBox(FIRST, 0.9),))]

    assert average_precision(frames) == pytest.approx(51 / RECALL_POINTS)


def test_a_detection_over_an_ignored_box_is_neither_found_nor_a_mistake() -> None:
    frames = [frame((FIRST,), (ScoredBox(FAR, 0.95), ScoredBox(FIRST, 0.9)), ignored=(FAR,))]

    assert average_precision(frames) == pytest.approx(1.0)


def test_two_detections_of_the_same_truth_count_the_second_as_a_mistake() -> None:
    frames = [frame((FIRST, SECOND), (ScoredBox(FIRST, 0.9), ScoredBox(FIRST, 0.8), ScoredBox(SECOND, 0.7)))]

    assert average_precision(frames) == pytest.approx((51 + 50 * 2 / 3) / RECALL_POINTS)


def test_an_overlap_below_the_threshold_is_a_mistake() -> None:
    shifted = Box(60, 0, 100, 100)
    frames = [frame((FIRST,), (ScoredBox(shifted, 0.9),))]

    assert average_precision(frames) == 0.0


def test_the_scores_of_all_frames_are_ranked_together() -> None:
    frames = [
        frame((FIRST,), (ScoredBox(FIRST, 0.6),)),
        frame((FIRST,), (ScoredBox(FAR, 0.9), ScoredBox(FIRST, 0.5))),
    ]

    assert average_precision(frames) == pytest.approx(2 / 3)


def test_no_detection_at_all_scores_zero() -> None:
    assert average_precision([frame((FIRST,), ())]) == 0.0


def test_measuring_without_any_counted_truth_is_refused() -> None:
    with pytest.raises(ValueError, match="no counted vehicle"):
        average_precision([frame((), (ScoredBox(FIRST, 0.9),))])
