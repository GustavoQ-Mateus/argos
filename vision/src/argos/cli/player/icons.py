from functools import cache

from argos.cli.player.contrast import Color
from argos.cli.player.style import ICON_STROKE
from argos.cli.player.vector import Polyline, blend, flatten_path, stroke_coverage

ICONS: dict[str, tuple[str, ...]] = {
    "video": (
        "m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5",
        "M4 6h10a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z",
    ),
    "triangle-alert": (
        "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3",
        "M12 9v4",
        "M12 17h.01",
    ),
    "file-text": (
        "M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z",
        "M14 2v4a2 2 0 0 0 2 2h4",
        "M10 9H8",
        "M16 13H8",
        "M16 17H8",
    ),
    "car": (
        "M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5"
        "c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2",
        "M5 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
        "M9 17h6",
        "M15 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
    ),
    "palette": (
        "M13 6.5a.5.5 0 1 0 1 0a.5.5 0 1 0-1 0",
        "M17 10.5a.5.5 0 1 0 1 0a.5.5 0 1 0-1 0",
        "M8 7.5a.5.5 0 1 0 1 0a.5.5 0 1 0-1 0",
        "M6 12.5a.5.5 0 1 0 1 0a.5.5 0 1 0-1 0",
        "M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.926 0 1.648-.746 1.648-1.688 0-.437-.18-.835-.437-1.125"
        "-.29-.289-.438-.652-.438-1.125a1.64 1.64 0 0 1 1.668-1.668h1.996c3.051 0 5.555-2.503 5.555-5.554"
        "C21.965 6.012 17.461 2 12 2z",
    ),
    "package": (
        "M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73"
        "l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z",
        "M12 22V12",
        "m3.3 7 7.703 4.734a2 2 0 0 0 1.994 0L20.7 7",
        "m7.5 4.27 9 5.15",
    ),
    "scan-search": (
        "M3 7V5a2 2 0 0 1 2-2h2",
        "M17 3h2a2 2 0 0 1 2 2v2",
        "M21 17v2a2 2 0 0 1-2 2h-2",
        "M7 21H5a2 2 0 0 1-2-2v-2",
        "M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0",
        "m16 16-1.9-1.9",
    ),
    "circle-check": ("M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0", "m9 12 2 2 4-4"),
    "circle-help": (
        "M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0",
        "M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3",
        "M12 17h.01",
    ),
    "circle-x": ("M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0", "m15 9-6 6", "m9 9 6 6"),
    "clock": ("M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0", "M12 6v6l4 2"),
    "hash": ("M4 9h16", "M4 15h16", "M10 3 8 21", "M16 3l-2 18"),
    "activity": (
        "M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18"
        "a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2",
    ),
}


@cache
def outline(name: str) -> tuple[Polyline, ...]:
    return tuple(line for data in ICONS[name] for line in flatten_path(data))


@cache
def icon_pixels(name: str, size: int, foreground: Color, background: Color) -> tuple[tuple[Color, ...], ...]:
    coverage = stroke_coverage(outline(name), size, ICON_STROKE)
    return tuple(tuple(blend(foreground, background, amount) for amount in row) for row in coverage)
