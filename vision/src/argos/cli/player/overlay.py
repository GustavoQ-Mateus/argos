from dataclasses import dataclass

from argos.cli.notice import PRODUCT_NOTICE
from argos.cli.player.geometry import to_window
from argos.cli.player.selection import PlayerComparison, Selection
from argos.cli.player.timeline import box_for_frame
from argos.cli.texts import feature_name, outcome_name, reason_name, text
from argos.matching.domain.comparison import Outcome
from argos.vision import BoundingBox

FONT_FRACTION_OF_WINDOW_HEIGHT = 0.04
FULL_HD_HEIGHT = 1080
MINIMUM_FONT_PIXELS_AT_FULL_HD = 40
PERCENT = 100


@dataclass(frozen=True, slots=True)
class OverlayLine:
    text: str
    outcome: Outcome | None = None


@dataclass(frozen=True, slots=True)
class Overlay:
    box: BoundingBox | None
    lines: tuple[OverlayLine, ...]
    notice: str


def font_pixels(window_height: int) -> int:
    return round(window_height * FONT_FRACTION_OF_WINDOW_HEIGHT)


def build_overlay(selection: Selection, frame_index: int, language: str, window: tuple[int, int]) -> Overlay:
    notice = text(language, PRODUCT_NOTICE)
    tracked = box_for_frame(selection.boxes, frame_index)
    if tracked is None:
        return Overlay(None, (), notice)
    heading = (
        OverlayLine(text(language, "player.identity").format(passage=selection.passage_id, camera=selection.camera_id)),
        OverlayLine(text(language, "player.confidence").format(percent=percent(selection.confidence))),
    )
    comparisons = tuple(comparison_line(comparison, language) for comparison in selection.comparisons)
    box = to_window(tracked.box, selection.frame_size, window)
    return Overlay(box, heading + comparisons, notice)


def comparison_line(comparison: PlayerComparison, language: str) -> OverlayLine:
    return OverlayLine(
        text(language, "player.comparison").format(
            feature=feature_name(language, comparison.feature),
            outcome=outcome_name(language, comparison.outcome),
            detail=detail_of(comparison, language),
        ),
        comparison.outcome,
    )


def detail_of(comparison: PlayerComparison, language: str) -> str:
    if comparison.outcome == Outcome.NOT_OBSERVED:
        return f" ({reason_name(language, comparison.reason)})" if comparison.reason else ""
    return f" ({percent(comparison.confidence)}%)" if comparison.confidence is not None else ""


def percent(confidence: float) -> int:
    return round(confidence * PERCENT)
