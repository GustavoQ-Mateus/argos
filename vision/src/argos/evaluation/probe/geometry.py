import math
from collections.abc import Sequence
from dataclasses import dataclass

Point = tuple[float, float, float]
Matrix = Sequence[Sequence[float]]


@dataclass(frozen=True, slots=True)
class PixelBox:
    left: int
    top: int
    right: int
    bottom: int

    @property
    def width(self) -> int:
        return self.right - self.left

    @property
    def height(self) -> int:
        return self.bottom - self.top


def to_camera_frame(inverse_matrix: Matrix, point: Point) -> Point:
    x, y, z = point
    return (
        inverse_matrix[0][0] * x + inverse_matrix[0][1] * y + inverse_matrix[0][2] * z + inverse_matrix[0][3],
        inverse_matrix[1][0] * x + inverse_matrix[1][1] * y + inverse_matrix[1][2] * z + inverse_matrix[1][3],
        inverse_matrix[2][0] * x + inverse_matrix[2][1] * y + inverse_matrix[2][2] * z + inverse_matrix[2][3],
    )


def focal_length_pixels(field_of_view_degrees: float, frame_width: int) -> float:
    return frame_width / (2.0 * math.tan(math.radians(field_of_view_degrees) / 2.0))


def project_box(
    camera_points: Sequence[Point], field_of_view_degrees: float, frame_width: int, frame_height: int
) -> PixelBox | None:
    if any(forward <= 0.0 for forward, _, _ in camera_points):
        return None
    focal = focal_length_pixels(field_of_view_degrees, frame_width)
    columns = [frame_width / 2.0 + focal * right / forward for forward, right, _ in camera_points]
    rows = [frame_height / 2.0 - focal * up / forward for forward, _, up in camera_points]
    box = PixelBox(math.floor(min(columns)), math.floor(min(rows)), math.ceil(max(columns)), math.ceil(max(rows)))
    if box.right <= 0 or box.bottom <= 0 or box.left >= frame_width or box.top >= frame_height:
        return None
    return box


def padded(box: PixelBox, top_ratio: float, side_ratio: float, frame_width: int, frame_height: int) -> PixelBox:
    side = round(box.width * side_ratio)
    top = round(box.height * top_ratio)
    bottom = round(box.height * side_ratio)
    return PixelBox(
        max(0, box.left - side),
        max(0, box.top - top),
        min(frame_width, box.right + side),
        min(frame_height, box.bottom + bottom),
    )


def is_inside(box: PixelBox, frame_width: int, frame_height: int) -> bool:
    return box.left >= 0 and box.top >= 0 and box.right <= frame_width and box.bottom <= frame_height
