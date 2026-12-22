import pytest

from argos.cli.player.layout import panel_position
from argos.cli.player.schedule import delay_milliseconds, is_late
from argos.vision import BoundingBox

WINDOW = (1920, 1080)
PANEL = (600, 250)
GAP = 10
BOTTOM_LIMIT = 1030


def position(box: BoundingBox) -> tuple[int, int]:
    return panel_position(box, PANEL, WINDOW, GAP, BOTTOM_LIMIT)


def test_the_panel_goes_above_the_box_when_there_is_room() -> None:
    assert position(BoundingBox(500, 600, 300, 200)) == (500, 340)


def test_the_panel_goes_below_the_box_when_the_box_is_at_the_top() -> None:
    assert position(BoundingBox(500, 100, 300, 200)) == (500, 310)


def test_the_panel_never_leaves_the_window_on_the_sides() -> None:
    assert position(BoundingBox(1800, 600, 100, 100))[0] == 1920 - 600
    assert position(BoundingBox(-50, 600, 100, 100))[0] == 0


def test_the_panel_never_covers_the_notice_at_the_bottom() -> None:
    left, top = position(BoundingBox(500, 90, 300, 900))

    assert left == 500
    assert top + PANEL[1] <= BOTTOM_LIMIT
    assert top >= 0


@pytest.mark.parametrize(("elapsed", "late"), [(0.0, False), (0.0999, False), (0.1, True), (5.0, True)])
def test_a_frame_is_late_when_the_whole_period_of_its_frame_has_passed(elapsed: float, late: bool) -> None:
    assert is_late(0, elapsed, 10.0) is late


def test_the_wait_for_a_frame_is_the_time_left_and_at_least_one_millisecond() -> None:
    assert delay_milliseconds(3, 0.1, 10.0) == 200
    assert delay_milliseconds(3, 0.5, 10.0) == 1
