import pytest

from argos.cli.player.geometry import to_window, window_size
from argos.vision import BoundingBox

FULL_HD = (1920, 1080)


def test_a_box_in_pixels_of_the_video_is_scaled_to_the_window() -> None:
    box = BoundingBox(left=960, top=540, width=192, height=108)

    drawn = to_window(box, FULL_HD, (1280, 720))

    assert drawn == BoundingBox(left=640, top=360, width=128, height=72)


def test_a_window_of_the_size_of_the_video_draws_the_box_where_it_is() -> None:
    box = BoundingBox(left=10, top=20, width=30, height=40)

    assert to_window(box, FULL_HD, FULL_HD) == box


def test_a_region_given_in_frame_pixels_stays_inside_its_vehicle_in_the_window() -> None:
    vehicle = BoundingBox(left=600, top=400, width=300, height=200)
    wheel = BoundingBox(left=630, top=520, width=60, height=60)

    drawn_vehicle = to_window(vehicle, FULL_HD, (1280, 720))
    drawn_wheel = to_window(wheel, FULL_HD, (1280, 720))

    assert drawn_vehicle.left <= drawn_wheel.left
    assert drawn_wheel.left + drawn_wheel.width <= drawn_vehicle.left + drawn_vehicle.width
    assert drawn_wheel.top + drawn_wheel.height <= drawn_vehicle.top + drawn_vehicle.height


@pytest.mark.parametrize(
    ("frame", "width", "expected"),
    [
        (FULL_HD, 1920, (1920, 1080)),
        (FULL_HD, 1600, (1600, 900)),
        ((1280, 720), 1920, (1920, 1080)),
        ((1000, 1000), 800, (800, 800)),
    ],
)
def test_the_window_keeps_the_format_of_the_video(
    frame: tuple[int, int], width: int, expected: tuple[int, int]
) -> None:
    assert window_size(frame, width) == expected
