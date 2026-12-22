from collections.abc import Sequence

from argos.vision import TrackedBox


def box_for_frame(boxes: Sequence[TrackedBox], frame_index: int) -> TrackedBox | None:
    earlier = [box for box in boxes if box.frame_index <= frame_index]
    if not earlier or frame_index > max(box.frame_index for box in boxes):
        return None
    return max(earlier, key=lambda box: box.frame_index)
