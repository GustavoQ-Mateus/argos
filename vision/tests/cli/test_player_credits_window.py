import tkinter

import pytest

from argos.cli.notice import LANGUAGES
from argos.cli.player.credits import credit_blocks
from argos.cli.player.window import make_painter
from argos.cli.texts import text

WINDOWS = [(1920, 1080), (1600, 900)]


@pytest.mark.integration
@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("window", WINDOWS)
def test_the_credits_fit_the_window_with_the_real_font_at_both_sizes(window: tuple[int, int], language: str) -> None:
    try:
        root = tkinter.Tk()
    except tkinter.TclError as error:
        pytest.skip(f"no screen to measure the font: {error}")
    try:
        canvas = tkinter.Canvas(root, width=window[0], height=window[1])
        painter = make_painter(root, canvas, window)

        layout = painter.credits_layout(credit_blocks(language), text(language, "credits.heading"))
        painter.paint_credits(layout, text(language, "product_notice"))
    finally:
        root.destroy()

    assert layout.fits
    assert layout.font_pixels >= round(window[1] * 0.04)
