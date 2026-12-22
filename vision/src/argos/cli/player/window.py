import ctypes
import queue
import sys
import time
import tkinter

from argos.cli.notice import PRODUCT_NOTICE
from argos.cli.player.credits import CREDITS_SECONDS, HEADING_KEY, CreditLayout, credit_blocks
from argos.cli.player.frames import EndOfVideo, FrameQueue, QueuedFrame
from argos.cli.player.geometry import Geometry, video_rectangle
from argos.cli.player.overlay import SceneBuilder
from argos.cli.player.painter import Painter, make_painter
from argos.cli.player.photo import Photo
from argos.cli.player.schedule import MILLISECONDS, delay_milliseconds, is_late
from argos.cli.player.selection import PlayerInputError, Selection
from argos.cli.texts import text

WINDOW_TITLE = "Argos"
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
        photo: Photo | None = None,
    ) -> None:
        self._selection = selection
        self._credits_seconds = credits_seconds
        self._photo = photo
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
        geometry = Geometry(self._size)
        video = video_rectangle(geometry.video_area, self._selection.frame_size)
        photo = tkinter.PhotoImage(master=root, width=video.width, height=video.height)
        canvas.create_image(video.left, video.top, image=photo, anchor=tkinter.NW)  # pyright: ignore[reportUnknownMemberType]
        painter = make_painter(root, canvas, self._size)
        scenes = SceneBuilder(self._selection, self._language, geometry)
        painter.prepare(scenes.decor(), self._selection.frame_size, self._photo)
        self._warm_up(painter, scenes)
        self._frames.start()
        self._wait_for_the_first_frames()
        self._started = time.perf_counter()
        root.after(RETRY_MILLISECONDS, lambda: self._show(root, photo, painter, scenes))

    def _warm_up(self, painter: Painter, scenes: SceneBuilder) -> None:
        if not self._selection.boxes:
            return
        painter.warm_up(scenes.at(self._selection.boxes[0].frame_index + 1))

    def _wait_for_the_first_frames(self) -> None:
        deadline = time.perf_counter() + PREFILL_TIMEOUT_SECONDS
        while not self._frames.has_buffered(PREFILL_FRAMES) and time.perf_counter() < deadline:
            time.sleep(PREFILL_STEP_SECONDS)

    def _show(self, root: tkinter.Tk, photo: tkinter.PhotoImage, painter: Painter, scenes: SceneBuilder) -> None:
        item = self._next_frame()
        if item is None:
            root.after(RETRY_MILLISECONDS, lambda: self._show(root, photo, painter, scenes))
            return
        if isinstance(item, EndOfVideo):
            self._end(root, painter)
            return
        root.tk.call(photo.name, "put", item.ppm, "-format", "ppm")
        painter.paint(scenes.at(item.index))
        root.update_idletasks()
        self.shown.append(item.index)
        elapsed = time.perf_counter() - self._started
        delay = delay_milliseconds(item.index + 1, elapsed, self._selection.frames_per_second)
        root.after(delay, lambda: self._show(root, photo, painter, scenes))

    def _end(self, root: tkinter.Tk, painter: Painter) -> None:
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
