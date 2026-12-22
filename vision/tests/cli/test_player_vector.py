import math

import pytest

from argos.cli.player.icons import ICONS, icon_pixels, outline
from argos.cli.player.vector import flatten_path, stroke_coverage, tokens

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
SIZES = [17, 22, 28]


def test_numbers_glued_by_a_sign_or_a_dot_are_read_apart() -> None:
    assert tokens("a.5.5 0 0 0-.752-.432") == ["a", ".5", ".5", "0", "0", "0", "-.752", "-.432"]


def test_a_line_with_relative_moves_is_followed_from_the_current_point() -> None:
    (line,) = flatten_path("M2 3h4v5l-1 1")

    assert line == [(2.0, 3.0), (6.0, 3.0), (6.0, 8.0), (5.0, 9.0)]


def test_pairs_after_a_move_are_lines() -> None:
    (line,) = flatten_path("M0 0 4 0 4 4")

    assert line == [(0.0, 0.0), (4.0, 0.0), (4.0, 4.0)]


def test_a_closed_path_returns_to_its_start() -> None:
    (line,) = flatten_path("M0 0h4v4z")

    assert line[-1] == (0.0, 0.0)


def test_an_arc_ends_at_the_point_asked_and_stays_on_the_circle() -> None:
    (line,) = flatten_path("M10 0a10 10 0 0 1-10 10")

    assert line[-1] == pytest.approx((0.0, 10.0))
    assert all(math.hypot(x, y) == pytest.approx(10.0, abs=0.01) for x, y in line)


def test_two_arcs_make_a_full_circle() -> None:
    (line,) = flatten_path("M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0")

    assert line[-1] == pytest.approx((2.0, 12.0))
    assert max(y for _, y in line) == pytest.approx(22.0, abs=0.05)


def test_a_curve_ends_at_its_end_point() -> None:
    (line,) = flatten_path("M0 0c0 4 4 4 4 0")

    assert line[-1] == pytest.approx((4.0, 0.0))


def test_a_path_with_text_that_is_not_a_path_is_refused() -> None:
    with pytest.raises(ValueError, match="unexpected"):
        flatten_path("M0 0 ?")


def test_a_stroke_covers_the_middle_of_the_line_fully_and_its_edge_partly() -> None:
    coverage = stroke_coverage([[(0.0, 12.0), (24.0, 12.0)]], 24, 3.0)

    middle = [row[12] for row in coverage]
    assert max(middle) == 1.0
    assert 0.0 < coverage[10][12] < 1.0
    assert coverage[0][12] == 0.0


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", sorted(ICONS))
def test_every_icon_draws_ink_with_smooth_edges_in_the_size_asked(name: str, size: int) -> None:
    pixels = icon_pixels(name, size, WHITE, BLACK)

    levels = {pixel[0] for row in pixels for pixel in row}
    assert len(pixels) == size
    assert all(len(row) == size for row in pixels)
    assert 255 in levels or max(levels) > 150
    assert len(levels) > 3


def test_the_ink_takes_the_color_asked_over_the_background_asked() -> None:
    red, panel = (255, 90, 82), (20, 20, 20)

    pixels = icon_pixels("circle-check", 22, red, panel)

    flat = {pixel for row in pixels for pixel in row}
    assert panel in flat
    assert red in flat or any(pixel[0] > 200 for pixel in flat)


def test_an_icon_asked_twice_is_made_once() -> None:
    assert icon_pixels("clock", 22, WHITE, BLACK) is icon_pixels("clock", 22, WHITE, BLACK)
    assert outline("clock") is outline("clock")
