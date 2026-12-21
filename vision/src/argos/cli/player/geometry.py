from argos.vision import BoundingBox

WINDOW_WIDTH = 1280
WINDOW_HEIGHT = WINDOW_WIDTH * 9 // 16


def to_window(box: BoundingBox, frame: tuple[int, int], window: tuple[int, int]) -> BoundingBox:
    horizontal = window[0] / frame[0]
    vertical = window[1] / frame[1]
    return BoundingBox(box.left * horizontal, box.top * vertical, box.width * horizontal, box.height * vertical)
