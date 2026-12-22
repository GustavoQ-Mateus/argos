import pytest

from argos.cli.player.layout import PROTECTED_ABOVE_FRACTION, panel_origin
from argos.cli.player.schedule import delay_milliseconds, is_late
from argos.vision import BoundingBox

WINDOW = (1920, 1080)
PANEL = (600, 250)
GAP = 10
BOTTOM_LIMIT = 1030


def origin(*boxes: BoundingBox) -> tuple[int, int]:
    return panel_origin(boxes, PANEL, WINDOW, GAP, BOTTOM_LIMIT)


BOTTOM_RIGHT = (WINDOW[0] - PANEL[0] - GAP, BOTTOM_LIMIT - PANEL[1] - GAP)
BOTTOM_LEFT = (GAP, BOTTOM_LIMIT - PANEL[1] - GAP)
TOP_RIGHT = (WINDOW[0] - PANEL[0] - GAP, GAP)
TOP_LEFT = (GAP, GAP)
BOX_AT_BOTTOM_RIGHT = BoundingBox(1400, 800, 300, 200)
BOX_AT_BOTTOM_LEFT = BoundingBox(100, 800, 300, 200)


def test_the_panel_goes_to_the_bottom_right_corner_when_nothing_is_there() -> None:
    assert origin(BoundingBox(500, 300, 300, 200)) == BOTTOM_RIGHT


def test_the_panel_leaves_a_corner_that_a_box_covers_for_a_free_one() -> None:
    assert origin(BOX_AT_BOTTOM_RIGHT) == BOTTOM_LEFT
    assert origin(BOX_AT_BOTTOM_RIGHT, BOX_AT_BOTTOM_LEFT) == TOP_RIGHT


def test_the_room_above_the_box_is_kept_free_for_what_is_on_the_roof() -> None:
    below_the_corner = BoundingBox(1400, PANEL[1] + 2 * GAP, 300, 300)
    assert below_the_corner.top - PROTECTED_ABOVE_FRACTION * below_the_corner.height < PANEL[1] + GAP

    assert origin(BOX_AT_BOTTOM_RIGHT, BOX_AT_BOTTOM_LEFT, below_the_corner) == TOP_LEFT


def test_a_box_far_enough_below_the_corner_leaves_the_corner_free() -> None:
    far_below = BoundingBox(1400, 600, 300, 100)

    assert origin(BOX_AT_BOTTOM_RIGHT, BOX_AT_BOTTOM_LEFT, far_below) == TOP_RIGHT


def test_the_corner_is_chosen_by_all_the_boxes_of_the_passage_not_by_one_frame() -> None:
    early = BoundingBox(100, 300, 200, 200)
    late = BoundingBox(1500, 800, 300, 200)

    assert origin(early) == BOTTOM_RIGHT
    assert origin(early, late) == BOTTOM_LEFT
    assert origin(late, early) == origin(early, late)


def test_the_panel_never_covers_the_notice_at_the_bottom_or_leaves_the_window() -> None:
    for boxes in ([BoundingBox(0, 0, 1920, 1080)], [BOX_AT_BOTTOM_RIGHT], [BOX_AT_BOTTOM_LEFT], []):
        left, top = origin(*boxes)

        assert top + PANEL[1] <= BOTTOM_LIMIT
        assert top >= 0
        assert 0 <= left <= WINDOW[0] - PANEL[0]


def test_when_no_corner_is_free_the_one_that_covers_the_least_is_chosen_and_a_tie_keeps_the_fixed_order() -> None:
    over_every_corner = [
        BoundingBox(1300, 760, 620, 270),
        BoundingBox(0, 760, 620, 270),
        BoundingBox(1300, 0, 620, 270),
        BoundingBox(0, 0, 620, 270),
    ]
    smaller_in_the_top_left = [*over_every_corner[:3], BoundingBox(100, 20, 100, 60)]

    assert origin(*over_every_corner) == BOTTOM_RIGHT
    assert origin(*smaller_in_the_top_left) == TOP_LEFT


@pytest.mark.parametrize(("elapsed", "late"), [(0.0, False), (0.0999, False), (0.1, True), (5.0, True)])
def test_a_frame_is_late_when_the_whole_period_of_its_frame_has_passed(elapsed: float, late: bool) -> None:
    assert is_late(0, elapsed, 10.0) is late


def test_the_wait_for_a_frame_is_the_time_left_and_at_least_one_millisecond() -> None:
    assert delay_milliseconds(3, 0.1, 10.0) == 200
    assert delay_milliseconds(3, 0.5, 10.0) == 1
