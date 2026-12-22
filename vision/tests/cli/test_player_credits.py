import json
from importlib.resources import files

import pytest

from argos.cli.notice import LANGUAGES
from argos.cli.player.credits import (
    BLOCKS,
    CREDITS_SECONDS,
    CreditBlock,
    credit_blocks,
    font_pixels,
    lay_out,
    wrap,
)
from argos.cli.player.style import MINIMUM_FONT_FRACTION

WINDOWS = [(1920, 1080), (1600, 900)]
FOOTER = 60
AVERAGE_GLYPH = 0.55


def measure(text: str, pixels: int, bold: bool) -> int:
    return round(len(text) * pixels * (AVERAGE_GLYPH + (0.05 if bold else 0.0)))


def messages(language: str) -> dict[str, str]:
    return json.loads(files("argos.cli.messages").joinpath(f"{language}.json").read_text(encoding="utf-8"))


def test_the_credits_stay_on_screen_for_fifteen_seconds() -> None:
    assert CREDITS_SECONDS == 15.0


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_block_has_a_title_and_a_text_in_both_languages(language: str) -> None:
    table = messages(language)

    for block in BLOCKS:
        assert table[f"credits.{block}.title"].strip()
        assert table[f"credits.{block}.text"].strip()


CARLA_CREDITS = {
    "pt-BR": (
        "Vídeos gerados com o simulador CARLA (carla.org). Os recursos do CARLA são distribuídos sob a "
        "licença CC-BY. Dosovitskiy et al., CARLA: An Open Urban Driving Simulator, CoRL 2017."
    ),
    "en": (
        "Videos generated with the CARLA simulator (carla.org). CARLA assets are distributed under the "
        "CC-BY license. Dosovitskiy et al., CARLA: An Open Urban Driving Simulator, CoRL 2017."
    ),
}


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_carla_credit_names_the_simulator_the_license_and_the_paper_without_a_version_of_the_license(
    language: str,
) -> None:
    blocks = credit_blocks(language)

    assert CreditBlock("CARLA", CARLA_CREDITS[language]) in blocks
    assert all("CC-BY 4.0" not in f"{block.title} {block.text}" for block in blocks)


EPIC_NOTICES = (
    "Argos uses Unreal\u00ae Engine. Unreal\u00ae is a trademark or registered trademark of Epic Games, Inc. "
    "in the United States of America and elsewhere.",
    "Unreal\u00ae Engine, Copyright 1998 \u2013 2026, Epic Games, Inc. All rights reserved.",
)


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_epic_credit_carries_the_two_original_notices_in_english_in_both_languages(language: str) -> None:
    epic = next(block for block in credit_blocks(language) if block.title == "Unreal Engine")

    assert all(notice in epic.text.split("\n") for notice in EPIC_NOTICES)


def test_the_credit_is_in_the_language_asked() -> None:
    assert credit_blocks("pt-BR")[0].text != credit_blocks("en")[0].text


def test_a_text_is_broken_into_lines_that_fit_the_width_and_keep_every_word() -> None:
    lines = wrap("one two three four five six", lambda line: len(line) * 10, 100)

    assert lines == ["one two", "three four", "five six"]


def test_a_word_longer_than_the_width_stays_whole_on_its_own_line() -> None:
    assert wrap("a extraordinarily b", lambda line: len(line) * 10, 50) == ["a", "extraordinarily", "b"]


def test_a_paragraph_break_is_kept() -> None:
    assert wrap("one\ntwo", lambda line: len(line) * 10, 1000) == ["one", "two"]


@pytest.mark.parametrize("window", WINDOWS)
@pytest.mark.parametrize("language", LANGUAGES)
def test_the_credits_fit_the_window_at_the_regular_size_of_the_text(window: tuple[int, int], language: str) -> None:
    layout = lay_out(credit_blocks(language), window, FOOTER, measure)

    assert layout.fits
    assert layout.font_pixels == font_pixels(window[1])
    assert layout.height <= window[1] - FOOTER
    assert max(measure(line.text, layout.font_pixels, line.bold) for line in layout.lines) <= window[0]


def test_a_long_text_shrinks_the_font_but_never_below_the_floor() -> None:
    long_block = CreditBlock("Title", "word " * 1500)

    layout = lay_out((long_block,), (1920, 1080), FOOTER, measure)

    assert layout.font_pixels == round(1080 * MINIMUM_FONT_FRACTION)
    assert not layout.fits


def test_a_text_that_fits_at_a_smaller_size_uses_the_biggest_size_that_fits() -> None:
    block = CreditBlock("Title", "word " * 300)

    layout = lay_out((block,), (1920, 1080), FOOTER, measure)

    assert round(1080 * MINIMUM_FONT_FRACTION) < layout.font_pixels < font_pixels(1080)
    assert layout.fits
