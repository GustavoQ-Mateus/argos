from tkinter import font as tkfont

from argos.cli.player.contrast import Color
from argos.cli.player.geometry import Rectangle
from argos.cli.player.labels import Area, place_label, suspect_area, suspect_label_origin
from argos.cli.player.overlay import BoxMark
from argos.cli.player.style import (
    ALERT,
    CORNER_ARM_HEIGHT,
    CORNER_ARM_LIMIT,
    CORNER_ARM_WIDTH,
    DARK,
    LABEL_FONT,
    LABEL_HEIGHT,
    LABEL_PADDING,
    LABEL_TEXT_LEFT,
    OTHER_BOX,
    OTHER_CORNER,
    OTHER_LINE,
    SUSPECT_CORNER,
    SUSPECT_LINE,
    TEXT,
    UNDERLAY_CORNER,
    UNDERLAY_LINE,
    hex_of,
)
from argos.cli.player.toolbox import MARKS, TOP_BAR, Toolbox
from argos.vision import BoundingBox

LABEL_TEXT_HEIGHT = 0.46


class MarksPainter:
    def __init__(self, toolbox: Toolbox, video: Rectangle) -> None:
        self._toolbox = toolbox
        self._canvas = toolbox.canvas
        self._video = video
        self._scale = toolbox.geometry.video_scale

    def paint(self, marks: tuple[BoxMark, ...]) -> None:
        self._canvas.delete(MARKS)
        suspect = next((mark for mark in marks if mark.suspect), None)
        others = [mark for mark in marks if not mark.suspect]
        for mark in others:
            self.draw_frame(mark.box, OTHER_BOX, OTHER_LINE, OTHER_CORNER)
        if suspect is not None:
            self.draw_frame(suspect.box, ALERT, SUSPECT_LINE, SUSPECT_CORNER)
        blocked: list[Area] = [] if suspect is None else [suspect_area(suspect.box, self._scale)]
        for mark in others:
            self.draw_other_label(mark, blocked)
        if suspect is not None:
            self.draw_suspect_label(suspect)
        self._canvas.tag_lower(MARKS, TOP_BAR)

    def draw_other_label(self, mark: BoxMark, blocked: list[Area]) -> None:
        if not mark.label:
            return
        size = self.label_size(mark.label, False)
        origin = place_label(mark.box, size, self._video, self._scale, blocked)
        if origin is None:
            return
        blocked.append((origin[0], origin[1], origin[0] + size[0], origin[1] + size[1]))
        self.draw_label(mark.label, origin, size, False)

    def draw_suspect_label(self, mark: BoxMark) -> None:
        if not mark.label:
            return
        size = self.label_size(mark.label, True)
        origin = suspect_label_origin(mark.box, size, self._video, self._scale)
        self.draw_label(mark.label, origin, size, True)

    def stroke(self, reference: float) -> int:
        return max(1, round(reference * self._scale))

    def draw_frame(self, box: BoundingBox, color: Color, line: float, corner: float) -> None:
        left, top = round(box.left), round(box.top)
        right, bottom = round(box.left + box.width), round(box.top + box.height)
        arm = round(min(box.width * CORNER_ARM_WIDTH, box.height * CORNER_ARM_HEIGHT, CORNER_ARM_LIMIT * self._scale))
        corners = (
            [(left, top + arm), (left, top), (left + arm, top)],
            [(right - arm, top), (right, top), (right, top + arm)],
            [(right, bottom - arm), (right, bottom), (right - arm, bottom)],
            [(left + arm, bottom), (left, bottom), (left, bottom - arm)],
        )
        for stroke, outline in ((self.stroke(line + UNDERLAY_LINE), DARK), (self.stroke(line), color)):
            self._canvas.create_rectangle(left, top, right, bottom, outline=hex_of(outline), width=stroke, tags=MARKS)
        for stroke, outline in ((self.stroke(corner + UNDERLAY_CORNER), DARK), (self.stroke(corner), color)):
            for points in corners:
                self._canvas.create_line(
                    points, fill=hex_of(outline), width=stroke, capstyle="projecting", joinstyle="miter", tags=MARKS
                )

    def draw_label(self, label: str, origin: tuple[int, int], size: tuple[int, int], suspect: bool) -> None:
        left, top = origin
        background, foreground = (ALERT, DARK) if suspect else (DARK, TEXT)
        self._canvas.create_rectangle(
            left, top, left + size[0], top + size[1], fill=hex_of(background), outline="", tags=MARKS
        )
        self._canvas.create_text(
            left + round(LABEL_TEXT_LEFT * self._scale),
            top + round(size[1] * LABEL_TEXT_HEIGHT),
            text=label,
            anchor="w",
            fill=hex_of(foreground),
            font=self.label_font(suspect),
            tags=MARKS,
        )

    def label_font(self, suspect: bool) -> tkfont.Font:
        return self._toolbox.font_of(max(1, round(LABEL_FONT * self._scale)), suspect)

    def label_size(self, label: str, suspect: bool) -> tuple[int, int]:
        font = self.label_font(suspect)
        return font.measure(label) + round(LABEL_PADDING * self._scale), round(LABEL_HEIGHT * self._scale)
