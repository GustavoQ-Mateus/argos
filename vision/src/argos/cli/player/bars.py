from dataclasses import dataclass

from argos.cli.player.geometry import Rectangle
from argos.cli.player.overlay import Decor, Scene
from argos.cli.player.style import (
    ALERT,
    AXIS_LABELS,
    BACKGROUND,
    BAR,
    CLOCK,
    COLUMN_GAP,
    COLUMNS_PER_SECOND,
    FONT_AXIS,
    FONT_BODY,
    FONT_BRAND,
    FONT_CAPTION,
    FONT_FOOTER,
    FOOTER_TEXT,
    HEAD,
    ICON_GAP,
    LINE_HEIGHT,
    MUTED,
    SEPARATOR,
    SIDE_MARGIN,
    TEXT,
    hex_of,
)
from argos.cli.player.timeline import clock
from argos.cli.player.toolbox import CHROME, LEGEND, TOP_BAR, Toolbox

TIMELINE_PADDING_TOP = 10
BARS_HEIGHT = 54
BARS_BOTTOM = 30
HEAD_HEIGHT = 64
HEAD_OVERSHOOT = 4
AXIS_BOTTOM = 5
HEAD_WIDTH = 2
LEGEND_SQUARE = 12
BRAND_ICON = 20
TIMELINE_ICON = 18
BRAND_GAP = 16
TOP_BAR_GAP = 9


@dataclass(frozen=True, slots=True)
class Track:
    left: int
    width: int
    bottom: int


class BarsPainter:
    def __init__(self, toolbox: Toolbox) -> None:
        self._toolbox = toolbox
        self._canvas = toolbox.canvas
        self._geometry = toolbox.geometry
        self._clock: int | None = None
        self._clock_item = 0
        self._revealed = -1
        self._column_items: list[int] = []
        self._head = 0
        self._legend_shown = False
        self._duration = 1.0

    def draw(self, decor: Decor) -> None:
        self._duration = max(decor.duration, 1e-6)
        self.draw_top_bar(decor)
        self.draw_timeline(decor)
        self.draw_footer(decor.notice)

    def draw_top_bar(self, decor: Decor) -> None:
        g = self._geometry
        tools = self._toolbox
        bar = g.top_bar
        tools.rectangle(bar, BACKGROUND, TOP_BAR)
        tools.rule(0, bar.bottom - 1, bar.right, TOP_BAR)
        middle = bar.height / 2
        x = g.edge(SIDE_MARGIN)
        brand = tools.font(FONT_BRAND, True)
        tools.write(x, middle, "Argos", brand, TEXT, TOP_BAR)
        x += brand.measure("Argos") + g.edge(BRAND_GAP + TOP_BAR_GAP)
        size = g.px(BRAND_ICON)
        tools.place_icon("video", x, middle - size / 2, BRAND_ICON, MUTED, BACKGROUND, TOP_BAR)
        x += size + g.edge(TOP_BAR_GAP)
        small = tools.font(FONT_BODY)
        tools.write(x, middle, decor.camera, small, MUTED, TOP_BAR)
        x += small.measure(decor.camera) + g.edge(2 * TOP_BAR_GAP)
        half = round(small.metrics("linespace") / 2)
        self._canvas.create_line(x, middle - half, x, middle + half, fill=hex_of(SEPARATOR), width=1, tags=TOP_BAR)
        tools.write(x + g.edge(SIDE_MARGIN), middle, decor.demo, small, MUTED, TOP_BAR)
        self._clock_item = self._canvas.create_text(
            bar.right - g.edge(SIDE_MARGIN), middle, text="", anchor="e", fill=hex_of(CLOCK), font=small, tags=TOP_BAR
        )

    def draw_footer(self, notice: str) -> None:
        g = self._geometry
        footer = g.footer
        self._toolbox.rectangle(footer, BACKGROUND, CHROME)
        self._toolbox.rule(0, footer.top, footer.right, CHROME)
        font = self._toolbox.font(FONT_FOOTER)
        self._toolbox.write(g.edge(SIDE_MARGIN), footer.top + footer.height / 2, notice, font, FOOTER_TEXT, CHROME)

    def track(self) -> Track:
        g = self._geometry
        block = g.timeline
        left = g.edge(SIDE_MARGIN)
        return Track(left, block.right - g.edge(SIDE_MARGIN) - left, block.bottom - g.edge(BARS_BOTTOM))

    def draw_timeline(self, decor: Decor) -> None:
        block = self._geometry.timeline
        self._toolbox.rectangle(block, BACKGROUND, CHROME)
        self._toolbox.rule(0, block.top, block.right, CHROME)
        self.draw_timeline_header(decor, block)
        track = self.track()
        self._toolbox.rule(track.left, track.bottom, track.left + track.width, CHROME)
        self.draw_columns(decor, track)
        self.draw_axis(decor, track, block)
        self.draw_head(track)
        self._revealed = -1

    def draw_timeline_header(self, decor: Decor, block: Rectangle) -> None:
        g = self._geometry
        tools = self._toolbox
        header = block.top + g.edge(TIMELINE_PADDING_TOP) + g.edge(FONT_CAPTION * LINE_HEIGHT) / 2
        small = tools.font(FONT_CAPTION)
        icon = g.px(TIMELINE_ICON)
        tools.place_icon("activity", g.edge(SIDE_MARGIN), header - icon / 2, TIMELINE_ICON, MUTED, BACKGROUND, CHROME)
        tools.write(g.edge(SIDE_MARGIN) + icon + g.edge(ICON_GAP), header, decor.timeline, small, MUTED, CHROME)
        right = block.right - g.edge(SIDE_MARGIN)
        legend_width = small.measure(decor.legend)
        square = g.px(LEGEND_SQUARE)
        tools.write(right, header, decor.legend, small, MUTED, LEGEND, "e")
        self._canvas.create_rectangle(
            right - legend_width - g.edge(ICON_GAP) - square,
            header - square / 2,
            right - legend_width - g.edge(ICON_GAP),
            header + square / 2,
            fill=hex_of(ALERT),
            outline="",
            tags=LEGEND,
        )
        self._canvas.itemconfigure(LEGEND, state="hidden")
        self._legend_shown = False

    def draw_columns(self, decor: Decor, track: Track) -> None:
        g = self._geometry
        height = g.edge(BARS_HEIGHT)
        count = len(decor.columns)
        gap = g.edge(COLUMN_GAP)
        column_width = (track.width - (count - 1) * gap) / count
        tallest = max((people for people, _ in decor.columns), default=1) or 1
        self._column_items = []
        for index, (people, suspect) in enumerate(decor.columns):
            top = track.bottom - max(1, round(people / tallest * height)) if people else track.bottom
            x0 = track.left + index * (column_width + gap)
            item = self._canvas.create_rectangle(
                round(x0),
                top,
                round(x0 + column_width),
                track.bottom,
                fill=hex_of(ALERT if suspect else BAR),
                outline="",
                state="hidden",
                tags=CHROME,
            )
            self._column_items.append(item)

    def draw_axis(self, decor: Decor, track: Track, block: Rectangle) -> None:
        g = self._geometry
        axis = self._toolbox.font(FONT_AXIS)
        for step in range(AXIS_LABELS):
            fraction = step / (AXIS_LABELS - 1)
            anchor = "sw" if step == 0 else "se" if step == AXIS_LABELS - 1 else "s"
            x = track.left + fraction * track.width
            self._toolbox.write(
                x, block.bottom - g.edge(AXIS_BOTTOM), clock(decor.duration * fraction), axis, MUTED, CHROME, anchor
            )

    def draw_head(self, track: Track) -> None:
        g = self._geometry
        bottom = track.bottom + g.edge(HEAD_OVERSHOOT)
        self._head = self._canvas.create_line(
            track.left,
            bottom - g.edge(HEAD_HEIGHT),
            track.left,
            bottom,
            fill=hex_of(HEAD),
            width=g.px(HEAD_WIDTH),
            tags=CHROME,
        )
        self._canvas.tag_raise(self._head)

    def update(self, scene: Scene) -> None:
        second = int(scene.seconds)
        if second != self._clock:
            self._clock = second
            self._canvas.itemconfigure(self._clock_item, text=scene.clock)
        self.reveal_columns(scene.seconds)
        if scene.alert is not None and not self._legend_shown:
            self._legend_shown = True
            self._canvas.itemconfigure(LEGEND, state="normal")
        self.move_head(scene.seconds)

    def reveal_columns(self, seconds: float) -> None:
        reached = min(int(seconds * COLUMNS_PER_SECOND), len(self._column_items) - 1)
        for index in range(self._revealed + 1, reached + 1):
            self._canvas.itemconfigure(self._column_items[index], state="normal")
        self._revealed = max(self._revealed, reached)

    def move_head(self, seconds: float) -> None:
        g = self._geometry
        track = self.track()
        x = track.left + min(seconds / self._duration, 1.0) * track.width
        bottom = track.bottom + g.edge(HEAD_OVERSHOOT)
        self._canvas.coords(self._head, x, bottom - g.edge(HEAD_HEIGHT), x, bottom)
