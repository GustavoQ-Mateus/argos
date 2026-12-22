import tkinter
from collections.abc import Sequence
from tkinter import font as tkfont

from argos.cli.player.bars import BarsPainter
from argos.cli.player.column import ColumnPainter
from argos.cli.player.credits import CreditBlock, CreditLayout, lay_out
from argos.cli.player.geometry import Geometry, video_rectangle
from argos.cli.player.marks import MarksPainter
from argos.cli.player.overlay import Decor, Scene
from argos.cli.player.photo import Photo
from argos.cli.player.style import BACKGROUND, LINE, MUTED, TEXT, hex_of
from argos.cli.player.toolbox import ALERT_TAG, CHROME, CREDITS, LIVE_TAG, MARKS, Toolbox, pick_families


class Painter:
    def __init__(self, canvas: tkinter.Canvas, window: tuple[int, int], regular: str, semibold: str | None) -> None:
        self._canvas = canvas
        self._geometry = Geometry(window)
        self._toolbox = Toolbox(canvas, self._geometry, regular, semibold)
        self._bars = BarsPainter(self._toolbox)
        self._marks: MarksPainter | None = None
        self._column: ColumnPainter | None = None
        canvas.configure(background=hex_of(BACKGROUND))

    def prepare(self, decor: Decor, frame_size: tuple[int, int], photo: Photo | None) -> None:
        video = video_rectangle(self._geometry.video_area, frame_size)
        self._marks = MarksPainter(self._toolbox, video)
        image = self._toolbox.photo_image(photo.ppm, photo.width, photo.height) if photo is not None else None
        self._column = ColumnPainter(self._toolbox, decor, image)
        self._bars.draw(decor)
        column = self._geometry.column
        self._canvas.create_line(
            column.left, column.top, column.left, self._geometry.footer.top, fill=hex_of(LINE), width=1, tags=CHROME
        )

    def paint(self, scene: Scene) -> None:
        marks, column = self.parts()
        marks.paint(scene.marks)
        column.update(scene)
        self._bars.update(scene)

    def warm_up(self, scene: Scene) -> None:
        marks, column = self.parts()
        marks.paint(scene.marks)
        column.update(scene)
        self._canvas.delete(MARKS, ALERT_TAG, LIVE_TAG)
        column.clear()

    def parts(self) -> tuple[MarksPainter, ColumnPainter]:
        if self._marks is None or self._column is None:
            raise RuntimeError("prepare must be called before painting")
        return self._marks, self._column

    def credits_layout(self, blocks: Sequence[CreditBlock], heading: str) -> CreditLayout:
        return lay_out(blocks, self._geometry.window, self._geometry.footer.height, self.measure_credit, heading)

    def measure_credit(self, content: str, pixels: int, bold: bool) -> int:
        return self._toolbox.font_of(pixels, bold).measure(content)

    def paint_credits(self, layout: CreditLayout, notice: str) -> None:
        g = self._geometry
        width, height = g.window
        self._canvas.delete("all")
        self._canvas.create_rectangle(0, 0, width, height, fill=hex_of(BACKGROUND), outline="", tags=CREDITS)
        top = (height - g.footer.height - layout.height) / 2
        colors = {"heading": TEXT, "title": MUTED, "body": TEXT}
        for row, line in enumerate(layout.lines):
            self._canvas.create_text(
                layout.margin,
                top + row * layout.line_height,
                text=line.text,
                anchor="nw",
                fill=hex_of(colors[line.kind]),
                font=self._toolbox.font_of(layout.font_pixels, line.bold),
                tags=CREDITS,
            )
        self._bars.draw_footer(notice)


def make_painter(root: tkinter.Tk, canvas: tkinter.Canvas, size: tuple[int, int]) -> Painter:
    default = tkfont.nametofont("TkDefaultFont", root=root).actual("family")
    regular, semibold = pick_families(tkfont.families(root), default)
    return Painter(canvas, size, regular, semibold)
