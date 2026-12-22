from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from argos.cli.player.style import CREDITS_FONT_FRACTION, MINIMUM_FONT_FRACTION
from argos.cli.texts import text

CREDITS_SECONDS = 15.0
BLOCKS = ("carla", "epic")
HEADING_KEY = "credits.heading"
MARGIN_FRACTION = 0.05
LINE_SPACING = 1.3

Measure = Callable[[str, int, bool], int]


def font_pixels(window_height: int) -> int:
    return round(window_height * CREDITS_FONT_FRACTION)


@dataclass(frozen=True, slots=True)
class CreditBlock:
    title: str
    text: str


@dataclass(frozen=True, slots=True)
class CreditLine:
    text: str
    bold: bool
    kind: Literal["heading", "title", "body"] = "body"


@dataclass(frozen=True, slots=True)
class CreditLayout:
    font_pixels: int
    line_height: int
    margin: int
    lines: tuple[CreditLine, ...]
    height: int
    fits: bool


def credit_blocks(language: str) -> tuple[CreditBlock, ...]:
    return tuple(
        CreditBlock(text(language, f"credits.{block}.title"), text(language, f"credits.{block}.text"))
        for block in BLOCKS
    )


def wrap(content: str, width_of: Callable[[str], int], max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in content.split("\n"):
        current = ""
        for word in paragraph.split():
            candidate = f"{current} {word}" if current else word
            if current and width_of(candidate) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
    return lines


def lay_out(
    blocks: Sequence[CreditBlock], window: tuple[int, int], footer_height: int, measure: Measure, heading: str = ""
) -> CreditLayout:
    width, height = window
    floor = round(height * MINIMUM_FONT_FRACTION)
    margin = round(height * MARGIN_FRACTION)
    available = height - footer_height - 2 * margin
    layout = arranged(blocks, heading, font_pixels(height), width - 2 * margin, measure, margin)
    pixels = layout.font_pixels
    while layout.height > available and pixels > floor:
        pixels -= 1
        layout = arranged(blocks, heading, pixels, width - 2 * margin, measure, margin)
    return CreditLayout(
        layout.font_pixels, layout.line_height, margin, layout.lines, layout.height, layout.height <= available
    )


def arranged(
    blocks: Sequence[CreditBlock], heading: str, pixels: int, max_width: int, measure: Measure, margin: int
) -> CreditLayout:
    lines: list[CreditLine] = []
    if heading:
        lines.append(CreditLine(heading, True, "heading"))
    for block in blocks:
        if lines:
            lines.append(CreditLine("", False))
        lines.append(CreditLine(block.title, True, "title"))
        lines.extend(
            CreditLine(line, False) for line in wrap(block.text, lambda c: measure(c, pixels, False), max_width)
        )
    line_height = round(pixels * LINE_SPACING)
    return CreditLayout(pixels, line_height, margin, tuple(lines), len(lines) * line_height, True)
