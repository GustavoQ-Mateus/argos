from argos.vision import BoundingBox


def window_size(frame: tuple[int, int], width: int) -> tuple[int, int]:
    return width, round(width * frame[1] / frame[0])


def to_window(box: BoundingBox, frame: tuple[int, int], window: tuple[int, int]) -> BoundingBox:
    horizontal = window[0] / frame[0]
    vertical = window[1] / frame[1]
    return BoundingBox(box.left * horizontal, box.top * vertical, box.width * horizontal, box.height * vertical)
