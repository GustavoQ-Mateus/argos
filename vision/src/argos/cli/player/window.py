import ctypes
import queue
import sys
import time
import tkinter
from collections.abc import Sequence
from tkinter import font as tkfont

from argos.cli.notice import PRODUCT_NOTICE
from argos.cli.player.credits import (
    CREDITS_SECONDS,
    HEADING_KEY,
    CreditBlock,
    CreditLayout,
    credit_blocks,
    lay_out,
)
from argos.cli.player.frames import EndOfVideo, FrameQueue, QueuedFrame
from argos.cli.player.geometry import to_window
from argos.cli.player.layout import panel_origin
from argos.cli.player.overlay import Overlay, build_overlay, font_pixels
from argos.cli.player.schedule import MILLISECONDS, delay_milliseconds, is_late
from argos.cli.player.selection import PlayerInputError, Selection
from argos.cli.player.style import (
    BOX_INNER,
    BOX_OUTER,
    GAP_FRACTION,
    INNER_STROKE_FRACTION,
    NOTICE_FONT_FRACTION,
    OUTCOME_TEXT,
    OUTER_STROKE_FRACTION,
    PADDING_FRACTION,
    PANEL,
    TEXT,
    hex_of,
)
from argos.cli.texts import text
from argos.vision import BoundingBox

WINDOW_TITLE = "Argos"
OVERLAY_TAG = "overlay"
PER_MONITOR_AWARE = 2
PREFILL_FRAMES = 8
PREFILL_TIMEOUT_SECONDS = 10.0
PREFILL_STEP_SECONDS = 0.02
GET_TIMEOUT_SECONDS = 0.005
RETRY_MILLISECONDS = 1


def enable_dpi_awareness() -> None:
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(PER_MONITOR_AWARE)


class PlayerWindow:
    def __init__(
        self,
        selection: Selection,
        language: str,
        size: tuple[int, int],
        frames: FrameQueue,
        credits_seconds: float = CREDITS_SECONDS,
    ) -> None:
        self._selection = selection
        self._credits_seconds = credits_seconds
        self._language = language
        self._size = size
        self._frames = frames
        self._started = 0.0
        self.shown: list[int] = []
        self.credits: CreditLayout | None = None

    def run(self) -> None:
        enable_dpi_awareness()
        root = tkinter.Tk()
        try:
            self._open(root)
            root.mainloop()
        finally:
            self._frames.stop()
            self._close(root)
        if self._frames.error is not None:
            raise self._frames.error

    def _open(self, root: tkinter.Tk) -> None:
        width, height = self._size
        if width > root.winfo_screenwidth() or height > root.winfo_screenheight():
            raise PlayerInputError(f"a window of {width}x{height} does not fit the screen, use a smaller --width")
        root.title(WINDOW_TITLE)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", root.destroy)
        canvas = tkinter.Canvas(root, width=width, height=height, highlightthickness=0, borderwidth=0)
        canvas.pack()
        photo = tkinter.PhotoImage(width=width, height=height)
        canvas.create_image(0, 0, image=photo, anchor=tkinter.NW)  # pyright: ignore[reportUnknownMemberType]
        passage_boxes = tuple(
            to_window(tracked.box, self._selection.frame_size, self._size) for tracked in self._selection.boxes
        )
        painter = make_painter(root, canvas, self._size, passage_boxes)
        self._frames.start()
        self._wait_for_the_first_frames()
        self._started = time.perf_counter()
        root.after(RETRY_MILLISECONDS, lambda: self._show(root, photo, painter))

    def _wait_for_the_first_frames(self) -> None:
        deadline = time.perf_counter() + PREFILL_TIMEOUT_SECONDS
        while not self._frames.has_buffered(PREFILL_FRAMES) and time.perf_counter() < deadline:
            time.sleep(PREFILL_STEP_SECONDS)

    def _show(self, root: tkinter.Tk, photo: tkinter.PhotoImage, painter: "Painter") -> None:
        item = self._next_frame()
        if item is None:
            root.after(RETRY_MILLISECONDS, lambda: self._show(root, photo, painter))
            return
        if isinstance(item, EndOfVideo):
            self._end(root, painter)
            return
        root.tk.call(photo.name, "put", item.ppm, "-format", "ppm")
        painter.paint(build_overlay(self._selection, item.index, self._language, self._size))
        root.update_idletasks()
        self.shown.append(item.index)
        elapsed = time.perf_counter() - self._started
        delay = delay_milliseconds(item.index + 1, elapsed, self._selection.frames_per_second)
        root.after(delay, lambda: self._show(root, photo, painter))

    def _end(self, root: tkinter.Tk, painter: "Painter") -> None:
        if self._frames.error is not None:
            root.destroy()
            return
        self.credits = painter.credits_layout(credit_blocks(self._language), text(self._language, HEADING_KEY))
        painter.paint_credits(self.credits, text(self._language, PRODUCT_NOTICE))
        root.update_idletasks()
        root.after(round(self._credits_seconds * MILLISECONDS), root.destroy)

    def _next_frame(self) -> QueuedFrame | EndOfVideo | None:
        try:
            item = self._frames.get(GET_TIMEOUT_SECONDS)
        except queue.Empty:
            return None
        while isinstance(item, QueuedFrame) and is_late(
            item.index, time.perf_counter() - self._started, self._selection.frames_per_second
        ):
            try:
                item = self._frames.get(GET_TIMEOUT_SECONDS)
            except queue.Empty:
                return item
        return item

    @staticmethod
    def _close(root: tkinter.Tk) -> None:
        try:
            root.destroy()
        except tkinter.TclError:
            return


class Painter:
    def __init__(
        self,
        canvas: tkinter.Canvas,
        size: tuple[int, int],
        text_font: tkfont.Font,
        notice_font: tkfont.Font,
        pixels: int,
        family: str,
        passage_boxes: Sequence[BoundingBox] = (),
    ) -> None:
        self._family = family
        self._passage_boxes = passage_boxes
        self._panel_origin: tuple[int, int] | None = None
        self._fonts: dict[tuple[int, bool], tkfont.Font] = {}
        self._canvas = canvas
        self._size = size
        self._text_font = text_font
        self._notice_font = notice_font
        self._padding = round(pixels * PADDING_FRACTION)
        self._gap = round(pixels * GAP_FRACTION)
        self._footer_height = notice_font.metrics("linespace") + 2 * self._padding

    def paint(self, overlay: Overlay) -> None:
        self._canvas.delete(OVERLAY_TAG)
        if overlay.box is not None and overlay.lines:
            self._paint_box(overlay)
            self._paint_panel(overlay)
        self._paint_notice(overlay.notice)

    def credits_layout(self, blocks: Sequence[CreditBlock], heading: str) -> CreditLayout:
        return lay_out(blocks, self._size, self._footer_height, self._measure, heading)

    def paint_credits(self, layout: CreditLayout, notice: str) -> None:
        width, height = self._size
        self._canvas.delete(OVERLAY_TAG)
        self._canvas.create_rectangle(0, 0, width, height, fill=hex_of(PANEL), outline="", tags=OVERLAY_TAG)
        top = (height - self._footer_height - layout.height) / 2
        for row, line in enumerate(layout.lines):
            self._canvas.create_text(
                layout.margin,
                top + row * layout.line_height,
                text=line.text,
                anchor="nw",
                fill=hex_of(TEXT),
                font=self._font(layout.font_pixels, line.bold),
                tags=OVERLAY_TAG,
            )
        self._paint_notice(notice)

    def _measure(self, content: str, pixels: int, bold: bool) -> int:
        return self._font(pixels, bold).measure(content)

    def _font(self, pixels: int, bold: bool) -> tkfont.Font:
        key = (pixels, bold)
        if key not in self._fonts:
            self._fonts[key] = tkfont.Font(
                self._canvas, family=self._family, size=-pixels, weight="bold" if bold else "normal"
            )
        return self._fonts[key]

    def _paint_box(self, overlay: Overlay) -> None:
        box = overlay.box
        if box is None:
            return
        height = self._size[1]
        coordinates = (box.left, box.top, box.left + box.width, box.top + box.height)
        for color, fraction in ((BOX_OUTER, OUTER_STROKE_FRACTION), (BOX_INNER, INNER_STROKE_FRACTION)):
            self._canvas.create_rectangle(
                *coordinates, outline=hex_of(color), width=max(1, round(height * fraction)), tags=OVERLAY_TAG
            )

    def _paint_panel(self, overlay: Overlay) -> None:
        box = overlay.box
        if box is None:
            return
        line_height = self._text_font.metrics("linespace")
        panel = (
            max(self._text_font.measure(line.text) for line in overlay.lines) + 2 * self._padding,
            len(overlay.lines) * line_height + 2 * self._padding,
        )
        if self._panel_origin is None:
            self._panel_origin = panel_origin(
                self._passage_boxes, panel, self._size, self._gap, self._size[1] - self._footer_height
            )
        left, top = self._panel_origin
        self._canvas.create_rectangle(
            left, top, left + panel[0], top + panel[1], fill=hex_of(PANEL), outline="", tags=OVERLAY_TAG
        )
        for row, line in enumerate(overlay.lines):
            self._canvas.create_text(
                left + self._padding,
                top + self._padding + row * line_height,
                text=line.text,
                anchor="nw",
                fill=hex_of(OUTCOME_TEXT[line.outcome]),
                font=self._text_font,
                tags=OVERLAY_TAG,
            )

    def _paint_notice(self, notice: str) -> None:
        width, height = self._size
        top = height - self._footer_height
        self._canvas.create_rectangle(0, top, width, height, fill=hex_of(PANEL), outline="", tags=OVERLAY_TAG)
        self._canvas.create_text(
            width / 2,
            top + self._footer_height / 2,
            text=notice,
            anchor="center",
            width=width - 2 * self._padding,
            fill=hex_of(TEXT),
            font=self._notice_font,
            tags=OVERLAY_TAG,
        )


def make_painter(
    root: tkinter.Tk, canvas: tkinter.Canvas, size: tuple[int, int], passage_boxes: Sequence[BoundingBox] = ()
) -> Painter:
    family = tkfont.nametofont("TkDefaultFont").actual("family")
    pixels = font_pixels(size[1])
    text_font = tkfont.Font(root, family=family, size=-pixels, weight="bold")
    notice_font = tkfont.Font(root, family=family, size=-round(pixels * NOTICE_FONT_FRACTION), weight="bold")
    return Painter(canvas, size, text_font, notice_font, pixels, family, passage_boxes)
