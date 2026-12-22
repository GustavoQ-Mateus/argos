import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.passage_quality import (
    PassageQuality,
    PassageTrace,
    judge_passages,
    match_passages,
)

LEFT_VEHICLE = Box(100, 100, 50, 50)
RIGHT_VEHICLE = Box(400, 100, 50, 50)
ELSEWHERE = Box(900, 900, 50, 50)
FRAMES = 10


def scene(frames: int = FRAMES) -> list[dict[str, Box]]:
    return [{"a": LEFT_VEHICLE, "b": RIGHT_VEHICLE} for _ in range(frames)]


def passage(passage_id: str, boxes: list[Box], first_frame: int = 0) -> PassageTrace:
    return PassageTrace(passage_id, {first_frame + offset: box for offset, box in enumerate(boxes)})


def test_a_passage_that_stays_on_one_vehicle_gets_its_identity_with_full_purity() -> None:
    matches = match_passages([passage("p1", [LEFT_VEHICLE] * 6)], scene())

    assert matches[0].identity == "a"
    assert matches[0].purity == 1.0


def test_the_best_overlapping_vehicle_of_each_frame_is_the_one_chosen() -> None:
    nearly_left = Box(110, 100, 50, 50)
    truths = [{"a": LEFT_VEHICLE, "b": Box(130, 100, 50, 50)}]

    matches = match_passages([passage("p1", [nearly_left])], truths)

    assert matches[0].identity == "a"


def test_a_passage_over_nothing_has_no_identity() -> None:
    matches = match_passages([passage("p1", [ELSEWHERE] * 4)], scene())

    assert matches[0].identity is None
    assert matches[0].purity == 0.0


def test_frames_where_no_vehicle_counts_do_not_match() -> None:
    truths = [{"a": LEFT_VEHICLE}, {}, {"a": LEFT_VEHICLE}]

    matches = match_passages([passage("p1", [LEFT_VEHICLE] * 3)], truths)

    assert matches[0].identity == "a"
    assert matches[0].purity == 1.0


def test_a_tie_between_two_vehicles_goes_to_the_first_identity_by_name() -> None:
    boxes = [LEFT_VEHICLE] * 3 + [RIGHT_VEHICLE] * 3

    matches = match_passages([passage("p1", boxes)], scene())

    assert matches[0].identity == "a"
    assert matches[0].purity == 0.5


def test_a_passage_with_half_of_each_vehicle_is_mixed() -> None:
    quality = judge_passages([passage("p1", [LEFT_VEHICLE] * 3 + [RIGHT_VEHICLE] * 3)], scene())

    assert quality.mixed == 1
    assert quality.bad == 1
    assert quality.bad_rate == 1.0


def test_one_box_in_ten_on_another_vehicle_is_still_pure_enough() -> None:
    boxes = [LEFT_VEHICLE] * 9 + [RIGHT_VEHICLE]

    quality = judge_passages([passage("p1", boxes)], scene())

    assert quality.mixed == 0
    assert quality.bad == 0


def test_purity_exactly_at_the_limit_is_not_mixed() -> None:
    boxes = [LEFT_VEHICLE] * 4 + [RIGHT_VEHICLE]

    quality = judge_passages([passage("p1", boxes)], scene())

    assert quality.mixed == 0


def test_two_passages_of_the_same_vehicle_are_both_broken() -> None:
    first = passage("p1", [LEFT_VEHICLE] * 4)
    second = passage("p2", [LEFT_VEHICLE] * 4, first_frame=5)

    quality = judge_passages([first, second], scene())

    assert quality.broken == 2
    assert quality.bad == 2
    assert quality.bad_rate == 1.0


def test_one_passage_per_vehicle_is_not_bad() -> None:
    quality = judge_passages([passage("p1", [LEFT_VEHICLE] * 4), passage("p2", [RIGHT_VEHICLE] * 4)], scene())

    assert quality.bad == 0
    assert quality.with_identity == 2
    assert quality.bad_rate == 0.0


def test_a_passage_can_be_both_mixed_and_broken_and_counts_once() -> None:
    mixed = passage("p1", [LEFT_VEHICLE] * 3 + [RIGHT_VEHICLE] * 3)
    other = passage("p2", [LEFT_VEHICLE] * 3, first_frame=6)

    quality = judge_passages([mixed, other], scene())

    assert quality.mixed == 1
    assert quality.broken == 2
    assert quality.bad == 2


def test_passages_without_identity_stay_out_of_the_rate() -> None:
    quality = judge_passages([passage("p1", [LEFT_VEHICLE] * 4), passage("p2", [ELSEWHERE] * 4)], scene())

    assert quality.with_identity == 1
    assert quality.without_identity == 1
    assert quality.bad_rate == 0.0


def test_no_passage_gives_a_zero_rate() -> None:
    assert judge_passages([], scene()).bad_rate == 0.0


def test_two_videos_are_summed_before_the_rate() -> None:
    clean = judge_passages([passage("p1", [LEFT_VEHICLE] * 4)], scene())
    broken = judge_passages([passage("p1", [LEFT_VEHICLE] * 4), passage("p2", [LEFT_VEHICLE] * 4, 5)], scene())

    combined = clean.plus(broken)

    assert combined == PassageQuality(with_identity=3, without_identity=0, mixed=0, broken=2, bad=2)
    assert combined.bad_rate == pytest.approx(2 / 3)
