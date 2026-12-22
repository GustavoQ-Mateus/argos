from argos.vision import BoundingBox


def panel_position(
    box: BoundingBox, panel: tuple[int, int], window: tuple[int, int], gap: int, bottom_limit: int
) -> tuple[int, int]:
    left = min(max(round(box.left), 0), window[0] - panel[0])
    above = round(box.top) - panel[1] - gap
    top = above if above >= 0 else round(box.top + box.height) + gap
    return left, max(min(top, bottom_limit - panel[1]), 0)
