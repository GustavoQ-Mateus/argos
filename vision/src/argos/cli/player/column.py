import tkinter
from tkinter import font as tkfont

from argos.cli.player.geometry import PHOTO_HEIGHT, Rectangle
from argos.cli.player.overlay import Alert, Decor, FeatureRow, LiveEntry, Scene
from argos.cli.player.style import (
    ALERT,
    ALERT_HEADER_HEIGHT,
    BACKGROUND,
    ENTRANCE_OFFSET,
    FEATURE_ROW_HEIGHT,
    FONT_BODY,
    FONT_BRAND,
    FONT_CAPTION,
    FONT_FIGURE,
    FONT_TITLE,
    FONT_VALUE,
    ICON_GAP,
    LINE,
    LIVE_ROW_HEIGHT,
    MUTED,
    SIDE_MARGIN,
    SURFACE,
    TEXT,
    TEXT_GAP,
    WARNING,
)
from argos.cli.player.toolbox import ALERT_TAG, LIVE_TAG, TOP_BAR, Toolbox, leading
from argos.matching.domain.comparison import Outcome

OUTCOME_ICONS = {Outcome.MATCHED: "circle-check", Outcome.MISMATCHED: "circle-x", Outcome.NOT_OBSERVED: "circle-help"}
OUTCOME_COLORS = {Outcome.MATCHED: TEXT, Outcome.MISMATCHED: ALERT, Outcome.NOT_OBSERVED: WARNING}
TITLE_ICON = 28
REPORT_ICON = 17
ROW_ICON = 22
OUTCOME_ICON = 21
IDENTITY_ICON = 17
REPORT_PADDING_TOP = 13
REPORT_PADDING_BOTTOM = 15
REPORT_GAP = 5
REPORT_LINES = 2
REPORT_LEADING = 1.05
CONFIDENCE_PADDING_TOP = 11
CONFIDENCE_PADDING_BOTTOM = 14
CONFIDENCE_BASELINE = 0.82
CONFIDENCE_BAR_GAP = 8
CONFIDENCE_BAR_HEIGHT = 4
IDENTITY_PADDING = 10
LIVE_PADDING_TOP = 14
LIVE_TITLE_GAP = 6
LIVE_SINCE_GAP = 12


class ColumnPainter:
    def __init__(self, toolbox: Toolbox, decor: Decor, photo: tkinter.PhotoImage | None) -> None:
        self._toolbox = toolbox
        self._canvas = toolbox.canvas
        self._geometry = toolbox.geometry
        self._decor = decor
        self._photo = photo
        self._alert: Alert | None = None
        self._live: tuple[LiveEntry, ...] | None = None
        self._offset = 0
        self._alert_bottom = float(self._geometry.column.top)

    def update(self, scene: Scene) -> None:
        g = self._geometry
        if scene.alert != self._alert:
            self._alert = scene.alert
            self._canvas.delete(ALERT_TAG)
            self._offset = 0
            self._live = None
            self._alert_bottom = g.column.top
            if scene.alert is not None:
                self._alert_bottom = self.draw_alert(scene.alert, g.column.top)
        self.slide_alert(scene.entering if scene.alert is not None else 1.0)
        if scene.live != self._live:
            self._live = scene.live
            self._canvas.delete(LIVE_TAG)
            self.draw_live(scene.live, self._alert_bottom, g.column)
            self._canvas.tag_raise(TOP_BAR)

    def clear(self) -> None:
        self._canvas.delete(ALERT_TAG, LIVE_TAG)
        self._alert = None
        self._live = None
        self._offset = 0
        self._alert_bottom = float(self._geometry.column.top)

    def slide_alert(self, entering: float) -> None:
        target = round(ENTRANCE_OFFSET * self._geometry.scale * (1 - entering) ** 3)
        if target == self._offset:
            return
        self._canvas.move(ALERT_TAG, 0, self._offset - target)  # pyright: ignore[reportUnknownMemberType]
        self._offset = target
        self._canvas.tag_raise(TOP_BAR)

    def margins(self) -> tuple[float, float]:
        g = self._geometry
        column = g.column
        return column.left + g.edge(SIDE_MARGIN), column.right - g.edge(SIDE_MARGIN)

    def draw_alert(self, alert: Alert, top: float) -> float:
        left, right = self.margins()
        y = self.draw_header(alert, top, left)
        y = self.draw_photo(y)
        y = self.draw_report(alert, y, left, right)
        y = self.draw_confidence(alert, y, left, right)
        for row in alert.rows:
            y = self.draw_row(row, y, left, right)
        return self.draw_identity(alert, y, left, right)

    def draw_header(self, alert: Alert, top: float, left: float) -> float:
        g = self._geometry
        tools = self._toolbox
        header = g.edge(ALERT_HEADER_HEIGHT)
        icon = g.px(TITLE_ICON)
        tools.place_icon("triangle-alert", left, top + (header - icon) / 2, TITLE_ICON, ALERT, BACKGROUND, ALERT_TAG)
        text_x = left + icon + g.edge(TEXT_GAP)
        title, sub = tools.font(FONT_TITLE, True), tools.font(FONT_CAPTION)
        first = top + (header - title.metrics("linespace") - sub.metrics("linespace")) / 2
        tools.write(text_x, first + title.metrics("linespace") / 2, alert.title, title, TEXT, ALERT_TAG)
        sub_middle = first + title.metrics("linespace") + sub.metrics("linespace") / 2
        tools.write(text_x, sub_middle, alert.subtitle, sub, MUTED, ALERT_TAG)
        tools.rule(self._geometry.column.left + 1, top + header, self._geometry.column.right, ALERT_TAG)
        return top + header + 1

    def draw_photo(self, top: float) -> float:
        column = self._geometry.column
        height = self._geometry.edge(PHOTO_HEIGHT)
        if self._photo is not None:
            self._canvas.create_image(column.left + 1, top, image=self._photo, anchor=tkinter.NW, tags=ALERT_TAG)  # pyright: ignore[reportUnknownMemberType]
        else:
            self._toolbox.rectangle((column.left + 1, top, column.right, top + height), SURFACE, ALERT_TAG)
        return top + height

    def draw_report(self, alert: Alert, top: float, left: float, right: float) -> float:
        g = self._geometry
        tools = self._toolbox
        column = g.column
        label, body = tools.font(FONT_CAPTION), tools.font(FONT_TITLE, True)
        body_lines = self.wrap_lines(alert.report_text, body, right - left, REPORT_LINES) if alert.report_text else []
        if not body_lines:
            return top
        line_height = round(leading(body) * REPORT_LEADING)
        height = (
            g.edge(REPORT_PADDING_TOP)
            + leading(label)
            + g.edge(REPORT_GAP)
            + len(body_lines) * line_height
            + g.edge(REPORT_PADDING_BOTTOM)
        )
        tools.rectangle((column.left + 1, top, column.right, top + height), SURFACE, ALERT_TAG)
        y = top + g.edge(REPORT_PADDING_TOP)
        size = g.px(REPORT_ICON)
        tools.place_icon("file-text", left, y + (leading(label) - size) / 2, REPORT_ICON, MUTED, SURFACE, ALERT_TAG)
        tools.write(left + size + g.edge(ICON_GAP), y + leading(label) / 2, alert.report_label, label, MUTED, ALERT_TAG)
        y += leading(label) + g.edge(REPORT_GAP)
        for line in body_lines:
            tools.write(left, y + line_height / 2, line, body, TEXT, ALERT_TAG)
            y += line_height
        tools.rule(column.left + 1, top + height, column.right, ALERT_TAG)
        return top + height + 1

    def wrap_lines(self, content: str, font: tkfont.Font, width: float, limit: int) -> list[str]:
        lines: list[str] = []
        current = ""
        for word in content.split():
            candidate = f"{current} {word}" if current else word
            if current and font.measure(candidate) > width:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
        if len(lines) > limit:
            lines = [*lines[: limit - 1], " ".join(lines[limit - 1 :])]
        return [self._toolbox.fit(line, font, width) for line in lines]

    def draw_confidence(self, alert: Alert, top: float, left: float, right: float) -> float:
        g = self._geometry
        tools = self._toolbox
        column = g.column
        label, value = tools.font(FONT_BODY), tools.font(FONT_FIGURE, True)
        y = top + g.edge(CONFIDENCE_PADDING_TOP)
        line = leading(value)
        baseline = y + round(line * CONFIDENCE_BASELINE)
        tools.baseline(left, baseline, alert.confidence_label, label, MUTED, ALERT_TAG)
        tools.baseline(right, baseline, alert.confidence_value, value, TEXT, ALERT_TAG, True)
        bar_top = y + line + g.edge(CONFIDENCE_BAR_GAP)
        bar = g.edge(CONFIDENCE_BAR_HEIGHT)
        tools.rectangle((left, bar_top, right, bar_top + bar), LINE, ALERT_TAG)
        filled = left + round((right - left) * alert.confidence_fraction)
        tools.rectangle((left, bar_top, filled, bar_top + bar), ALERT, ALERT_TAG)
        bottom = bar_top + bar + g.edge(CONFIDENCE_PADDING_BOTTOM)
        tools.rule(column.left + 1, bottom, column.right, ALERT_TAG)
        return bottom + 1

    def draw_row(self, row: FeatureRow, top: float, left: float, right: float) -> float:
        g = self._geometry
        tools = self._toolbox
        column = g.column
        height = g.edge(FEATURE_ROW_HEIGHT)
        middle = top + height / 2
        size = g.px(ROW_ICON)
        tools.place_icon(row.icon, left, middle - size / 2, ROW_ICON, MUTED, BACKGROUND, ALERT_TAG)
        mark = g.px(OUTCOME_ICON)
        mark_left = right - mark
        color = OUTCOME_COLORS[row.outcome]
        tools.place_icon(
            OUTCOME_ICONS[row.outcome], mark_left, middle - mark / 2, OUTCOME_ICON, color, BACKGROUND, ALERT_TAG
        )
        text_x = left + size + g.edge(TEXT_GAP)
        label, value, percent = tools.font(FONT_CAPTION), tools.font(FONT_VALUE, True), tools.font(FONT_BRAND)
        limit = mark_left - g.edge(TEXT_GAP)
        if row.percent:
            limit -= percent.measure(row.percent) + g.edge(TEXT_GAP)
            tools.write(mark_left - g.edge(TEXT_GAP), middle, row.percent, percent, TEXT, ALERT_TAG, "e")
        first = middle - (label.metrics("linespace") + value.metrics("linespace")) / 2
        tools.write(
            text_x,
            first + label.metrics("linespace") / 2,
            tools.fit(row.label, label, limit - text_x),
            label,
            MUTED,
            ALERT_TAG,
        )
        tools.write(
            text_x,
            first + label.metrics("linespace") + value.metrics("linespace") / 2,
            tools.fit(row.value, value, limit - text_x),
            value,
            color,
            ALERT_TAG,
        )
        tools.rule(column.left + 1, top + height, column.right, ALERT_TAG)
        return top + height + 1

    def draw_identity(self, alert: Alert, top: float, left: float, right: float) -> float:
        g = self._geometry
        tools = self._toolbox
        column = g.column
        font = tools.font(FONT_CAPTION)
        height = g.edge(IDENTITY_PADDING) * 2 + leading(font)
        middle = top + height / 2
        size = g.px(IDENTITY_ICON)
        tools.place_icon("clock", left, middle - size / 2, IDENTITY_ICON, MUTED, BACKGROUND, ALERT_TAG)
        tools.write(left + size + g.edge(ICON_GAP), middle, alert.since, font, MUTED, ALERT_TAG)
        identity = tools.fit(alert.passage_id, font, (right - left) / 2)
        tools.write(right, middle, identity, font, MUTED, ALERT_TAG, "e")
        hash_left = right - font.measure(identity) - g.edge(ICON_GAP) - size
        tools.place_icon("hash", hash_left, middle - size / 2, IDENTITY_ICON, MUTED, BACKGROUND, ALERT_TAG)
        tools.rule(column.left + 1, top + height, column.right, ALERT_TAG)
        return top + height + 1

    def draw_live(self, live: tuple[LiveEntry, ...], top: float, column: Rectangle) -> None:
        if not live:
            return
        g = self._geometry
        tools = self._toolbox
        left, right = self.margins()
        head, item = tools.font(FONT_BODY, True), tools.font(FONT_BODY)
        title_top = top + g.edge(LIVE_PADDING_TOP)
        title_height = head.metrics("linespace")
        row = g.edge(LIVE_ROW_HEIGHT)
        first = title_top + title_height + g.edge(LIVE_TITLE_GAP)
        capacity = int((column.bottom - first) // row)
        shown, hidden = live, 0
        if len(live) > capacity:
            shown = live[: max(capacity - 1, 0)]
            hidden = len(live) - len(shown)
        tools.write(left, title_top + title_height / 2, self._decor.live, head, TEXT, LIVE_TAG)
        tools.write(right, title_top + title_height / 2, str(len(live)), item, MUTED, LIVE_TAG, "e")
        y = first
        for entry in shown:
            self.draw_entry(entry, y + row / 2, left, right, head, item)
            y += row
        if hidden and capacity >= 1:
            tools.write(left, y + row / 2, self._decor.more.format(count=hidden), item, MUTED, LIVE_TAG)

    def draw_entry(
        self, entry: LiveEntry, middle: float, left: float, right: float, head: tkfont.Font, item: tkfont.Font
    ) -> None:
        tools = self._toolbox
        since = item.measure(entry.since)
        font = head if entry.suspect else item
        label = tools.fit(entry.label, font, right - left - since - self._geometry.edge(LIVE_SINCE_GAP))
        tools.write(left, middle, label, font, ALERT if entry.suspect else TEXT, LIVE_TAG)
        tools.write(right, middle, entry.since, item, MUTED, LIVE_TAG, "e")
