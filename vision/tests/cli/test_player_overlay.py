import pytest

from argos.cli.notice import PRODUCT_NOTICE, message
from argos.cli.player.contrast import contrast_ratio
from argos.cli.player.overlay import MINIMUM_FONT_PIXELS_AT_FULL_HD, build_overlay, font_pixels
from argos.cli.player.selection import PlayerComparison, Selection
from argos.cli.player.style import BOX_INNER, BOX_OUTER, OUTCOME_TEXT, PANEL, TEXT, hex_of
from argos.matching.domain.comparison import Outcome
from argos.vision import BoundingBox, Feature, NotObservedReason, TrackedBox

FULL_HD = (1920, 1080)
HALF = (960, 540)
STRONG_CONTRAST = 7.0
READABLE_CONTRAST = 4.5
BACKGROUND_LEVELS = range(256)


def selection() -> Selection:
    boxes = tuple(TrackedBox(index, index / 10, BoundingBox(100 + index, 200, 400, 300), 0.9) for index in (4, 5, 6))
    comparisons = (
        PlayerComparison(Feature.COLOR, Outcome.MATCHED, 0.91, None),
        PlayerComparison(Feature.CARGO, Outcome.MISMATCHED, 0.7, None),
        PlayerComparison(Feature.LICENSE_PLATE, Outcome.NOT_OBSERVED, None, NotObservedReason.NOT_SUPPORTED_YET),
    )
    return Selection("scenarios/val01/video.webm", "cam0", 10.0, FULL_HD, "cam0-p1", 1, 0.55, boxes, comparisons)


def test_the_box_of_the_frame_is_scaled_to_the_window() -> None:
    overlay = build_overlay(selection(), 5, "pt-BR", HALF)

    assert overlay.box == BoundingBox(52.5, 100.0, 200.0, 150.0)


def test_the_panel_shows_the_identity_the_confidence_and_each_comparison_in_portuguese() -> None:
    overlay = build_overlay(selection(), 5, "pt-BR", FULL_HD)

    assert [line.text for line in overlay.lines] == [
        "cam0-p1 | câmera cam0",
        "Confiança 55%",
        "cor: bateu (91%)",
        "carga no teto: divergiu (70%)",
        "placa: não observada (ainda não suportada)",
    ]
    assert [line.outcome for line in overlay.lines] == [
        None,
        None,
        Outcome.MATCHED,
        Outcome.MISMATCHED,
        Outcome.NOT_OBSERVED,
    ]


def test_the_language_changes_the_words() -> None:
    overlay = build_overlay(selection(), 5, "en", FULL_HD)

    assert overlay.lines[1].text == "Confidence 55%"
    assert overlay.lines[2].text == "color: matched (91%)"


def test_the_notice_of_the_project_is_always_in_the_window_in_the_language_asked() -> None:
    assert build_overlay(selection(), 5, "en", FULL_HD).notice == message("en", PRODUCT_NOTICE)
    assert build_overlay(selection(), 5, "pt-BR", FULL_HD).notice == message("pt-BR", PRODUCT_NOTICE)


def test_outside_the_passage_there_is_no_box_and_no_panel_but_the_notice_stays() -> None:
    overlay = build_overlay(selection(), 12, "pt-BR", FULL_HD)

    assert overlay.box is None
    assert overlay.lines == ()
    assert overlay.notice == message("pt-BR", PRODUCT_NOTICE)


def test_the_overlay_never_carries_a_plate() -> None:
    overlay = build_overlay(selection(), 5, "pt-BR", FULL_HD)

    assert "ABC" not in " ".join(line.text for line in overlay.lines)


def test_the_text_is_big_enough_for_a_phone_and_grows_with_the_window() -> None:
    assert font_pixels(1080) >= MINIMUM_FONT_PIXELS_AT_FULL_HD
    assert font_pixels(540) * 2 == pytest.approx(font_pixels(1080), abs=1)


def test_the_text_over_its_panel_has_a_strong_contrast() -> None:
    assert contrast_ratio(TEXT, PANEL) >= STRONG_CONTRAST


def test_the_two_strokes_of_the_box_stand_out_from_any_gray_background() -> None:
    assert contrast_ratio(BOX_OUTER, BOX_INNER) >= STRONG_CONTRAST
    for level in BACKGROUND_LEVELS:
        background = (level, level, level)
        best = max(contrast_ratio(background, BOX_OUTER), contrast_ratio(background, BOX_INNER))
        assert best >= READABLE_CONTRAST, level


def test_the_contrast_of_black_on_white_is_the_maximum() -> None:
    assert contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    assert contrast_ratio((10, 10, 10), (10, 10, 10)) == pytest.approx(1.0)


def test_every_color_of_a_result_reads_on_the_panel_and_the_words_still_say_the_result() -> None:
    for color in OUTCOME_TEXT.values():
        assert contrast_ratio(color, PANEL) >= STRONG_CONTRAST
    assert len(set(OUTCOME_TEXT.values())) == len(OUTCOME_TEXT)


def test_a_color_is_given_as_the_text_tk_understands() -> None:
    assert hex_of((255, 0, 16)) == "#ff0010"
