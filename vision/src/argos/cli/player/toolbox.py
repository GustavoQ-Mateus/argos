import tkinter
from collections.abc import Sequence
from tkinter import font as tkfont
from typing import Literal

from argos.cli.player.contrast import Color
from argos.cli.player.geometry import Geometry, Rectangle
from argos.cli.player.icons import icon_pixels
from argos.cli.player.style import LINE, LINE_HEIGHT, hex_of

CHROME = "chrome"
TOP_BAR = "topbar"
MARKS = "marks"
ALERT_TAG = "alert"
LIVE_TAG = "live"
LEGEND = "legend"
CREDITS = "credits"
REGULAR_FAMILIES = ("Segoe UI Variable Display", "Segoe UI")
SEMIBOLD_FAMILIES = ("Segoe UI Variable Display Semib", "Segoe UI Semibold")
ELLIPSIS = "\u2026"
Anchor = Literal["nw", "n", "ne", "w", "center", "e", "sw", "s", "se"]


def pick_families(available: Sequence[str], fallback: str) -> tuple[str, str | None]:
    regular = next((name for name in REGULAR_FAMILIES if name in available), fallback)
    semibold = next((name for name in SEMIBOLD_FAMILIES if name in available), None)
    return regular, semibold


def leading(font: tkfont.Font) -> int:
    return round(abs(int(font.cget("size"))) * LINE_HEIGHT)


class Toolbox:
    def __init__(self, canvas: tkinter.Canvas, geometry: Geometry, regular: str, semibold: str | None) -> None:
        self.canvas = canvas
        self.geometry = geometry
        self._regular = regular
        self._semibold = semibold
        self._fonts: dict[tuple[int, bool], tkfont.Font] = {}
        self._images: dict[tuple[object, ...], tkinter.PhotoImage] = {}

    def font(self, reference: float, semibold: bool = False) -> tkfont.Font:
        return self.font_of(self.geometry.px(reference), semibold)

    def font_of(self, pixels: int, semibold: bool) -> tkfont.Font:
        key = (pixels, semibold)
        if key not in self._fonts:
            family = self._semibold if semibold and self._semibold else self._regular
            heavy = semibold and self._semibold is None
            self._fonts[key] = tkfont.Font(
                self.canvas, family=family, size=-pixels, weight="bold" if heavy else "normal"
            )
        return self._fonts[key]

    def image_of(self, name: str, size: int, color: Color, background: Color) -> tkinter.PhotoImage:
        key = (name, size, color, background)
        if key not in self._images:
            image = tkinter.PhotoImage(master=self.canvas, width=size, height=size)
            rows = icon_pixels(name, size, color, background)
            image.put(" ".join("{" + " ".join(hex_of(pixel) for pixel in row) + "}" for row in rows))
            self._images[key] = image
        return self._images[key]

    def photo_image(self, ppm: bytes, width: int, height: int) -> tkinter.PhotoImage:
        image = tkinter.PhotoImage(master=self.canvas, width=width, height=height)
        self.canvas.tk.call(image.name, "put", ppm, "-format", "ppm")
        return image

    def place_icon(
        self, name: str, x: float, y: float, reference: float, color: Color, background: Color, tag: str
    ) -> None:
        size = self.geometry.px(reference)
        self.canvas.create_image(  # pyright: ignore[reportUnknownMemberType]
            round(x), round(y), image=self.image_of(name, size, color, background), anchor=tkinter.NW, tags=tag
        )

    def rectangle(self, area: Rectangle | tuple[float, float, float, float], color: Color, tag: str) -> None:
        if isinstance(area, Rectangle):
            area = (area.left, area.top, area.right, area.bottom)
        self.canvas.create_rectangle(*area, fill=hex_of(color), outline="", tags=tag)

    def rule(self, left: float, top: float, right: float, tag: str) -> None:
        self.canvas.create_rectangle(
            round(left), round(top), round(right), round(top) + 1, fill=hex_of(LINE), outline="", tags=tag
        )

    def write(
        self, x: float, y: float, content: str, font: tkfont.Font, color: Color, tag: str, anchor: Anchor = "w"
    ) -> None:
        self.canvas.create_text(
            round(x), round(y), text=content, anchor=anchor, fill=hex_of(color), font=font, tags=tag
        )

    def baseline(
        self, x: float, baseline: float, content: str, font: tkfont.Font, color: Color, tag: str, right: bool = False
    ) -> None:
        anchor = "se" if right else "sw"
        self.write(x, baseline + font.metrics("descent"), content, font, color, tag, anchor)

    def fit(self, content: str, font: tkfont.Font, width: float) -> str:
        if font.measure(content) <= width:
            return content
        while content and font.measure(content + ELLIPSIS) > width:
            content = content[:-1]
        return content.rstrip() + ELLIPSIS
