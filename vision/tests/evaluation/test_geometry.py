import math
import struct
import zlib

import pytest

from argos.evaluation.probe.geometry import (
    PixelBox,
    focal_length_pixels,
    is_inside,
    padded,
    project_box,
    to_camera_frame,
)
from argos.evaluation.probe.png import changed_share, crop_to_rgb, encode_png
from argos.evaluation.probe.positions import compare_runs
from argos.evaluation.probe.video import check_build

IDENTITY = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]


def test_the_focal_length_of_a_ninety_degree_view_is_half_the_frame_width() -> None:
    assert focal_length_pixels(90.0, 1920) == pytest.approx(960.0)


def test_a_box_straight_ahead_projects_around_the_frame_center() -> None:
    corners = [(10.0, -1.0, -0.5), (10.0, 1.0, -0.5), (10.0, -1.0, 0.5), (10.0, 1.0, 0.5)]

    box = project_box(corners, 90.0, 1920, 1080)

    assert box == PixelBox(864, 492, 1056, 588)
    assert box is not None
    assert box.width == 192


def test_a_box_behind_the_camera_is_not_projected() -> None:
    assert project_box([(-1.0, 0.0, 0.0), (5.0, 0.0, 0.0)], 90.0, 1920, 1080) is None


def test_a_box_outside_the_frame_is_not_projected() -> None:
    assert project_box([(1.0, 50.0, 0.0), (1.0, 60.0, 0.0)], 90.0, 1920, 1080) is None


def test_points_are_taken_to_the_camera_frame_with_the_inverse_matrix() -> None:
    shifted = [[1.0, 0.0, 0.0, -2.0], [0.0, 1.0, 0.0, 1.0], [0.0, 0.0, 1.0, 0.0]]

    assert to_camera_frame(shifted, (5.0, 1.0, 3.0)) == (3.0, 2.0, 3.0)
    assert to_camera_frame(IDENTITY, (1.0, 2.0, 3.0)) == (1.0, 2.0, 3.0)


def test_padding_gives_the_same_top_margin_to_every_box_of_the_same_height() -> None:
    box = PixelBox(100, 200, 300, 300)

    region = padded(box, 0.35, 0.10, 1920, 1080)

    assert region == PixelBox(80, 165, 320, 310)
    assert is_inside(region, 1920, 1080)
    assert not is_inside(PixelBox(-1, 0, 10, 10), 1920, 1080)


def test_a_crop_converts_blue_green_red_alpha_to_red_green_blue() -> None:
    bgra = bytes([1, 2, 3, 255, 4, 5, 6, 255, 7, 8, 9, 255, 10, 11, 12, 255])

    assert crop_to_rgb(bgra, 2, PixelBox(1, 0, 2, 2)) == bytes([6, 5, 4, 12, 11, 10])


def test_an_encoded_png_has_the_signature_the_size_and_decodable_pixels() -> None:
    rgb = bytes([255, 0, 0, 0, 255, 0])

    png = encode_png(rgb, 2, 1)

    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", png[16:24]) == (2, 1)
    start = png.index(b"IDAT") + 4
    length = struct.unpack(">I", png[start - 8 : start - 4])[0]
    assert zlib.decompress(png[start : start + length]) == b"\x00" + rgb


def test_the_changed_share_counts_pixels_that_differ() -> None:
    assert changed_share(bytes([0, 0, 0, 200, 9, 9]), bytes([0, 0, 0, 1, 9, 9])) == 0.5


def test_the_changed_share_ignores_small_differences_from_render_noise() -> None:
    assert changed_share(bytes([100, 0, 0, 100, 0, 0]), bytes([110, 0, 0, 90, 0, 0])) == 0.0
    with pytest.raises(ValueError, match="same size"):
        changed_share(b"abc", b"abcdef")


def test_runs_within_ten_centimeters_are_equal() -> None:
    first = [((0.0, 0.0, 0.0), (10.0, 0.0, 0.0))]
    second = [((0.0, 0.05, 0.0), (10.0, 0.0, 0.08))]

    comparison = compare_runs(first, second, 0.10)

    assert comparison.frames_over_tolerance == 0
    assert comparison.largest_difference_meters == pytest.approx(0.08)
    assert comparison.same_shape


def test_the_first_frame_over_the_tolerance_is_reported() -> None:
    first = [((0.0, 0.0, 0.0),), ((1.0, 0.0, 0.0),), ((2.0, 0.0, 0.0),)]
    second = [((0.0, 0.0, 0.0),), ((1.0, 0.0, 0.0),), ((2.0, 0.5, 0.0),)]

    comparison = compare_runs(first, second, 0.10)

    assert comparison.first_frame_over_tolerance == 2
    assert comparison.frames_over_tolerance == 1
    assert math.isclose(comparison.largest_difference_meters, 0.5)


def test_runs_with_different_shapes_are_not_the_same() -> None:
    assert not compare_runs([((0.0, 0.0, 0.0),)], [((0.0, 0.0, 0.0),), ((0.0, 0.0, 0.0),)], 0.1).same_shape


def test_a_build_with_gpl_or_nonfree_or_without_vp9_has_problems() -> None:
    assert check_build("configuration: --enable-version3", "V libvpx-vp9") == []
    assert len(check_build("--enable-gpl --enable-nonfree", "V libvpx-vp9")) == 2
    assert check_build("--enable-version3", "V libx264") == ["the build has no libvpx-vp9 encoder"]
