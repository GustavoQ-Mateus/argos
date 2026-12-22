import pytest

from argos.cli.player.contrast import contrast_ratio
from argos.cli.player.style import (
    ALERT,
    BACKGROUND,
    BAR,
    CLOCK,
    DARK,
    FOOTER_TEXT,
    MUTED,
    OTHER_BOX,
    SURFACE,
    TEXT,
    WARNING,
    hex_of,
)

READABLE = 4.5
GRAPHIC = 3.0
STRONG = 7.0
GRAYS = range(256)


@pytest.mark.parametrize("color", [TEXT, MUTED, WARNING, ALERT, CLOCK, FOOTER_TEXT])
def test_every_text_color_reads_on_the_black_of_the_window(color: tuple[int, int, int]) -> None:
    assert contrast_ratio(color, BACKGROUND) >= READABLE


@pytest.mark.parametrize("color", [TEXT, MUTED])
def test_the_text_over_the_report_block_reads_too(color: tuple[int, int, int]) -> None:
    assert contrast_ratio(color, SURFACE) >= READABLE


def test_the_main_text_and_the_secondary_text_have_a_strong_contrast() -> None:
    assert contrast_ratio(TEXT, BACKGROUND) >= STRONG
    assert contrast_ratio(MUTED, BACKGROUND) >= STRONG


def test_the_label_on_the_dark_chip_reads() -> None:
    assert contrast_ratio(TEXT, DARK) >= STRONG
    assert contrast_ratio(DARK, ALERT) >= READABLE


def test_the_bars_of_the_timeline_and_the_icons_stand_out_from_the_black() -> None:
    assert contrast_ratio(BAR, BACKGROUND) >= 2.0
    for color in (MUTED, WARNING, ALERT, TEXT):
        assert contrast_ratio(color, BACKGROUND) >= GRAPHIC


def test_the_box_of_the_other_vehicles_stands_out_from_any_gray_background_with_its_dark_outline() -> None:
    for level in GRAYS:
        background = (level, level, level)
        best = max(contrast_ratio(background, DARK), contrast_ratio(background, OTHER_BOX))
        assert best >= GRAPHIC, level


def test_the_red_line_of_the_suspect_stands_out_from_its_dark_outline() -> None:
    assert contrast_ratio(ALERT, DARK) >= GRAPHIC


def test_the_light_line_of_the_other_vehicles_stands_out_from_its_dark_outline() -> None:
    assert contrast_ratio(OTHER_BOX, DARK) >= STRONG


def test_the_contrast_of_black_on_white_is_the_maximum() -> None:
    assert contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    assert contrast_ratio((10, 10, 10), (10, 10, 10)) == pytest.approx(1.0)


def test_a_color_is_given_as_the_text_tk_understands() -> None:
    assert hex_of((255, 0, 16)) == "#ff0010"
