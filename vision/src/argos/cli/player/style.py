from argos.cli.player.contrast import Color
from argos.matching.domain.comparison import Outcome

TEXT: Color = (255, 255, 255)
PANEL: Color = (16, 16, 16)
BOX_OUTER: Color = (0, 0, 0)
BOX_INNER: Color = (255, 255, 255)
OUTCOME_TEXT: dict[Outcome | None, Color] = {
    None: TEXT,
    Outcome.MATCHED: (140, 255, 160),
    Outcome.MISMATCHED: (255, 150, 150),
    Outcome.NOT_OBSERVED: (255, 215, 130),
}
OUTER_STROKE_FRACTION = 0.006
INNER_STROKE_FRACTION = 0.002
PADDING_FRACTION = 0.4
GAP_FRACTION = 0.3
NOTICE_FONT_FRACTION = 0.6
MINIMUM_FONT_FRACTION = 0.024


def hex_of(color: Color) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)
