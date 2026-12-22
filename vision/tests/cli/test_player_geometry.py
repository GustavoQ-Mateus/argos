import pytest

from argos.cli.player.geometry import Geometry, Rectangle, decode_size, to_window, video_rectangle, window_size
from argos.vision import BoundingBox

FULL_HD = (1920, 1080)


def measures(rectangle: Rectangle) -> tuple[int, int, int, int]:
    return rectangle.left, rectangle.top, rectangle.width, rectangle.height


WINDOWS = [(1920, 1080), (1600, 900), (1280, 720)]


def test_the_window_keeps_the_format_of_the_layout_whatever_the_video_is() -> None:
    assert window_size(1920) == (1920, 1080)
    assert window_size(1600) == (1600, 900)
    assert window_size(1000) == (1000, 562)


def test_at_full_hd_the_blocks_have_the_measures_of_the_approved_layout() -> None:
    geometry = Geometry(FULL_HD)

    assert measures(geometry.top_bar) == (0, 0, 1920, 48)
    assert measures(geometry.video_area) == (0, 48, 1520, 855)
    assert measures(geometry.column) == (1520, 48, 400, 988)
    assert measures(geometry.timeline) == (0, 903, 1520, 133)
    assert measures(geometry.footer) == (0, 1036, 1920, 44)


@pytest.mark.parametrize("window", WINDOWS)
def test_the_blocks_touch_without_gaps_or_overlaps_at_any_size(window: tuple[int, int]) -> None:
    geometry = Geometry(window)

    assert geometry.top_bar.bottom == geometry.video_area.top == geometry.column.top
    assert geometry.video_area.bottom == geometry.timeline.top
    assert geometry.timeline.bottom == geometry.column.bottom == geometry.footer.top
    assert geometry.footer.bottom == window[1]
    assert geometry.video_area.right == geometry.timeline.right == geometry.column.left
    assert geometry.column.right == window[0]


def test_a_measure_grows_with_the_window_and_never_vanishes() -> None:
    assert Geometry(FULL_HD).px(22) == 22
    assert Geometry((1600, 900)).px(22) == 18
    assert Geometry((320, 180)).px(2) == 1


def test_the_video_of_the_same_format_fills_the_area() -> None:
    area = Geometry(FULL_HD).video_area

    assert measures(video_rectangle(area, FULL_HD)) == (0, 48, 1520, 855)


def test_a_video_of_another_format_is_centered_in_the_area_without_stretching() -> None:
    area = Geometry(FULL_HD).video_area

    narrow = video_rectangle(area, (1000, 1000))

    assert (narrow.width, narrow.height) == (855, 855)
    assert narrow.left == (1520 - 855) // 2
    assert narrow.top == 48


def test_the_video_is_decoded_at_the_size_it_is_shown() -> None:
    assert decode_size(FULL_HD, FULL_HD) == (1520, 855)
    assert decode_size((1600, 900), FULL_HD) == (1266, 712)


def test_a_box_in_pixels_of_the_video_is_scaled_and_moved_to_the_video_in_the_window() -> None:
    video = Geometry(FULL_HD).video_area
    box = BoundingBox(left=960, top=540, width=192, height=108)

    drawn = to_window(box, FULL_HD, video)

    assert drawn == BoundingBox(left=760.0, top=48 + 427.5, width=152.0, height=85.5)


def test_a_region_in_frame_pixels_stays_inside_its_vehicle_in_the_window() -> None:
    video = video_rectangle(Geometry(FULL_HD).video_area, FULL_HD)
    vehicle = BoundingBox(left=600, top=400, width=300, height=200)
    wheel = BoundingBox(left=630, top=520, width=60, height=60)

    drawn_vehicle = to_window(vehicle, FULL_HD, video)
    drawn_wheel = to_window(wheel, FULL_HD, video)

    assert drawn_vehicle.left <= drawn_wheel.left
    assert drawn_wheel.left + drawn_wheel.width <= drawn_vehicle.left + drawn_vehicle.width
    assert drawn_wheel.top + drawn_wheel.height <= drawn_vehicle.top + drawn_vehicle.height
