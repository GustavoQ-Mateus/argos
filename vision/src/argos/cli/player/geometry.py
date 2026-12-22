from dataclasses import dataclass

from argos.vision import BoundingBox

REFERENCE_WIDTH = 1920
REFERENCE_HEIGHT = 1080
TOP_BAR = 48
VIDEO_WIDTH = 1520
VIDEO_HEIGHT = 855
TIMELINE_HEIGHT = 133
FOOTER_HEIGHT = 44
PHOTO_HEIGHT = 212


@dataclass(frozen=True, slots=True)
class Rectangle:
    left: int
    top: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height


@dataclass(frozen=True, slots=True)
class Geometry:
    window: tuple[int, int]

    @property
    def scale(self) -> float:
        return self.window[0] / REFERENCE_WIDTH

    @property
    def video_scale(self) -> float:
        return self.scale * VIDEO_WIDTH / REFERENCE_WIDTH

    def px(self, reference: float) -> int:
        return max(1, round(reference * self.scale))

    def edge(self, reference: float) -> int:
        return round(reference * self.scale)

    @property
    def top_bar(self) -> Rectangle:
        return Rectangle(0, 0, self.window[0], self.edge(TOP_BAR))

    @property
    def video_area(self) -> Rectangle:
        top = self.edge(TOP_BAR)
        return Rectangle(0, top, self.edge(VIDEO_WIDTH), self.edge(TOP_BAR + VIDEO_HEIGHT) - top)

    @property
    def column(self) -> Rectangle:
        left = self.edge(VIDEO_WIDTH)
        top = self.edge(TOP_BAR)
        return Rectangle(left, top, self.window[0] - left, self.edge(REFERENCE_HEIGHT - FOOTER_HEIGHT) - top)

    @property
    def timeline(self) -> Rectangle:
        top = self.edge(TOP_BAR + VIDEO_HEIGHT)
        return Rectangle(0, top, self.edge(VIDEO_WIDTH), self.edge(TOP_BAR + VIDEO_HEIGHT + TIMELINE_HEIGHT) - top)

    @property
    def footer(self) -> Rectangle:
        top = self.edge(REFERENCE_HEIGHT - FOOTER_HEIGHT)
        return Rectangle(0, top, self.window[0], self.window[1] - top)


def window_size(width: int) -> tuple[int, int]:
    return width, round(width * REFERENCE_HEIGHT / REFERENCE_WIDTH)


def video_rectangle(area: Rectangle, frame: tuple[int, int]) -> Rectangle:
    scale = min(area.width / frame[0], area.height / frame[1])
    width, height = round(frame[0] * scale), round(frame[1] * scale)
    return Rectangle(area.left + (area.width - width) // 2, area.top + (area.height - height) // 2, width, height)


def decode_size(window: tuple[int, int], frame: tuple[int, int]) -> tuple[int, int]:
    video = video_rectangle(Geometry(window).video_area, frame)
    return video.width, video.height


def to_window(box: BoundingBox, frame: tuple[int, int], video: Rectangle) -> BoundingBox:
    horizontal = video.width / frame[0]
    vertical = video.height / frame[1]
    return BoundingBox(
        video.left + box.left * horizontal,
        video.top + box.top * vertical,
        box.width * horizontal,
        box.height * vertical,
    )
