import math
import re
from collections.abc import Sequence

from argos.cli.player.contrast import Color
from argos.cli.player.style import ICON_VIEWBOX, SAMPLES_PER_SIDE

Point = tuple[float, float]
Polyline = list[Point]

NUMBER = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")
COMMAND = re.compile(r"[MmLlHhVvCcSsAaZz]")
CURVE_STEPS = 12
ARC_STEP = math.pi / 12


def tokens(data: str) -> list[str]:
    found: list[str] = []
    position = 0
    while position < len(data):
        character = data[position]
        if character in " ,\n\t":
            position += 1
            continue
        if COMMAND.match(character):
            found.append(character)
            position += 1
            continue
        match = NUMBER.match(data, position)
        if match is None:
            raise ValueError(f"unexpected text in the path at {position}")
        found.append(match.group())
        position = match.end()
    return found


def bezier(start: Point, first: Point, second: Point, end: Point) -> Polyline:
    points: Polyline = []
    for step in range(1, CURVE_STEPS + 1):
        t = step / CURVE_STEPS
        u = 1 - t
        points.append(
            (
                u**3 * start[0] + 3 * u * u * t * first[0] + 3 * u * t * t * second[0] + t**3 * end[0],
                u**3 * start[1] + 3 * u * u * t * first[1] + 3 * u * t * t * second[1] + t**3 * end[1],
            )
        )
    return points


def arc(start: Point, radii: Point, rotation: float, large: bool, sweep: bool, end: Point) -> Polyline:
    if start == end:
        return []
    radius_x, radius_y = abs(radii[0]), abs(radii[1])
    if radius_x == 0 or radius_y == 0:
        return [end]
    angle = math.radians(rotation)
    cosine, sine = math.cos(angle), math.sin(angle)
    half_x, half_y = (start[0] - end[0]) / 2, (start[1] - end[1]) / 2
    moved_x = cosine * half_x + sine * half_y
    moved_y = -sine * half_x + cosine * half_y
    excess = moved_x**2 / radius_x**2 + moved_y**2 / radius_y**2
    if excess > 1:
        radius_x, radius_y = radius_x * math.sqrt(excess), radius_y * math.sqrt(excess)
    numerator = radius_x**2 * radius_y**2 - radius_x**2 * moved_y**2 - radius_y**2 * moved_x**2
    denominator = radius_x**2 * moved_y**2 + radius_y**2 * moved_x**2
    factor = math.sqrt(max(numerator / denominator, 0.0)) * (-1 if large == sweep else 1)
    center_x_moved = factor * radius_x * moved_y / radius_y
    center_y_moved = -factor * radius_y * moved_x / radius_x
    center_x = cosine * center_x_moved - sine * center_y_moved + (start[0] + end[0]) / 2
    center_y = sine * center_x_moved + cosine * center_y_moved + (start[1] + end[1]) / 2
    first = math.atan2((moved_y - center_y_moved) / radius_y, (moved_x - center_x_moved) / radius_x)
    last = math.atan2((-moved_y - center_y_moved) / radius_y, (-moved_x - center_x_moved) / radius_x)
    delta = last - first
    if sweep and delta < 0:
        delta += 2 * math.pi
    if not sweep and delta > 0:
        delta -= 2 * math.pi
    steps = max(2, math.ceil(abs(delta) / ARC_STEP))
    points: Polyline = []
    for step in range(1, steps + 1):
        theta = first + delta * step / steps
        x = radius_x * math.cos(theta)
        y = radius_y * math.sin(theta)
        points.append((cosine * x - sine * y + center_x, sine * x + cosine * y + center_y))
    return points


class PathReader:
    def __init__(self, data: str) -> None:
        self.items = tokens(data)
        self.position = 0
        self.current: Point = (0.0, 0.0)
        self.origin: Point = (0.0, 0.0)
        self.control: Point | None = None
        self.paths: list[Polyline] = []

    def number(self) -> float:
        value = float(self.items[self.position])
        self.position += 1
        return value

    def flag(self) -> bool:
        return self.number() != 0

    def read(self) -> list[Polyline]:
        command = ""
        while self.position < len(self.items):
            if COMMAND.fullmatch(self.items[self.position]):
                command = self.items[self.position]
                self.position += 1
            elif command in ("M", "m"):
                command = "L" if command == "M" else "l"
            self.run(command)
        return self.paths

    def run(self, command: str) -> None:
        relative = command.islower()
        kind = command.upper()
        base = self.current if relative else (0.0, 0.0)
        if kind == "Z":
            self.line_to(self.origin)
            return
        if kind == "M":
            self.current = self.origin = (base[0] + self.number(), base[1] + self.number())
            self.paths.append([self.current])
            self.control = None
        elif kind == "L":
            self.line_to((base[0] + self.number(), base[1] + self.number()))
        elif kind == "H":
            self.line_to((base[0] + self.number(), self.current[1]))
        elif kind == "V":
            self.line_to((self.current[0], base[1] + self.number()))
        elif kind in ("C", "S"):
            self.curve(kind, base)
        elif kind == "A":
            radii = (self.number(), self.number())
            rotation = self.number()
            large, sweep = self.flag(), self.flag()
            end = (base[0] + self.number(), base[1] + self.number())
            self.extend(arc(self.current, radii, rotation, large, sweep, end), end)

    def line_to(self, end: Point) -> None:
        self.extend([end], end)

    def curve(self, kind: str, base: Point) -> None:
        if kind == "C":
            first = (base[0] + self.number(), base[1] + self.number())
        else:
            known = self.control or self.current
            first = (2 * self.current[0] - known[0], 2 * self.current[1] - known[1])
        second = (base[0] + self.number(), base[1] + self.number())
        end = (base[0] + self.number(), base[1] + self.number())
        self.extend(bezier(self.current, first, second, end), end)
        self.control = second

    def extend(self, points: Polyline, end: Point) -> None:
        if not self.paths:
            self.paths.append([self.current])
        self.paths[-1].extend(points)
        self.current = end


def flatten_path(data: str) -> list[Polyline]:
    return PathReader(data).read()


def segments_of(polylines: Sequence[Polyline]) -> list[tuple[Point, Point]]:
    return [(line[index], line[index + 1]) for line in polylines for index in range(len(line) - 1)]


def distance_to_segment(point: Point, segment: tuple[Point, Point]) -> float:
    (start_x, start_y), (end_x, end_y) = segment
    run, rise = end_x - start_x, end_y - start_y
    length = run * run + rise * rise
    along = 0.0 if length == 0 else ((point[0] - start_x) * run + (point[1] - start_y) * rise) / length
    along = min(max(along, 0.0), 1.0)
    return math.hypot(point[0] - (start_x + along * run), point[1] - (start_y + along * rise))


def stroke_coverage(polylines: Sequence[Polyline], size: int, stroke: float) -> list[list[float]]:
    samples = size * SAMPLES_PER_SIDE
    scale = size / ICON_VIEWBOX
    half = stroke * scale / 2
    hits = [bytearray(samples) for _ in range(samples)]
    for start, end in segments_of(polylines):
        low_x = max(0, math.floor((min(start[0], end[0]) * scale - half) * SAMPLES_PER_SIDE))
        high_x = min(samples - 1, math.ceil((max(start[0], end[0]) * scale + half) * SAMPLES_PER_SIDE))
        low_y = max(0, math.floor((min(start[1], end[1]) * scale - half) * SAMPLES_PER_SIDE))
        high_y = min(samples - 1, math.ceil((max(start[1], end[1]) * scale + half) * SAMPLES_PER_SIDE))
        scaled = ((start[0] * scale, start[1] * scale), (end[0] * scale, end[1] * scale))
        for row in range(low_y, high_y + 1):
            for column in range(low_x, high_x + 1):
                point = ((column + 0.5) / SAMPLES_PER_SIDE, (row + 0.5) / SAMPLES_PER_SIDE)
                if distance_to_segment(point, scaled) <= half:
                    hits[row][column] = 1
    coverage: list[list[float]] = []
    for row in range(size):
        cells: list[float] = []
        for column in range(size):
            inside = sum(
                hits[row * SAMPLES_PER_SIDE + vertical][column * SAMPLES_PER_SIDE + horizontal]
                for vertical in range(SAMPLES_PER_SIDE)
                for horizontal in range(SAMPLES_PER_SIDE)
            )
            cells.append(inside / (SAMPLES_PER_SIDE * SAMPLES_PER_SIDE))
        coverage.append(cells)
    return coverage


def blend(foreground: Color, background: Color, amount: float) -> Color:
    red, green, blue = (round(f * amount + b * (1 - amount)) for f, b in zip(foreground, background, strict=True))
    return red, green, blue
