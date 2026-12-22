from argos.cli.player.timeline import box_for_frame
from argos.vision import BoundingBox, TrackedBox


def tracked(frame_index: int, left: float) -> TrackedBox:
    return TrackedBox(frame_index, frame_index / 10, BoundingBox(left, 0, 10, 10), 0.9)


BOXES = (tracked(4, 40), tracked(5, 50), tracked(8, 80))


def test_the_box_of_the_frame_is_the_one_with_that_frame_index() -> None:
    assert box_for_frame(BOXES, 5) == tracked(5, 50)
    assert box_for_frame(BOXES, 8) == tracked(8, 80)


def test_a_frame_between_two_boxes_keeps_the_previous_one() -> None:
    assert box_for_frame(BOXES, 6) == tracked(5, 50)
    assert box_for_frame(BOXES, 7) == tracked(5, 50)


def test_a_frame_before_the_passage_or_after_it_has_no_box() -> None:
    assert box_for_frame(BOXES, 3) is None
    assert box_for_frame(BOXES, 9) is None


def test_a_passage_without_boxes_never_has_one() -> None:
    assert box_for_frame((), 0) is None


def test_the_boxes_of_a_passage_may_come_in_any_order() -> None:
    assert box_for_frame((tracked(8, 80), tracked(4, 40), tracked(5, 50)), 5) == tracked(5, 50)
