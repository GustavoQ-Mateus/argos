import numpy as np
import pytest

from argos.cli.player.photo import best_box, frame_at, is_whole, make_photo, resize, source_rectangle
from argos.vision import BoundingBox, TrackedBox

FRAME = (1920, 1080)


def tracked(index: int, left: float, top: float, width: float, height: float) -> TrackedBox:
    return TrackedBox(index, index / 30, BoundingBox(left, top, width, height), 0.9)


def test_the_biggest_whole_box_is_the_one_for_the_photo() -> None:
    boxes = (
        tracked(1, 600, 300, 200, 150),
        tracked(2, 500, 300, 400, 300),
        tracked(3, 0, 100, 900, 800),
    )

    best = best_box(boxes, FRAME)

    assert best is not None
    assert best.frame_index == 2


def test_when_no_box_is_whole_the_biggest_one_is_used() -> None:
    boxes = (tracked(1, 0, 0, 200, 150), tracked(2, 0, 0, 900, 800))

    best = best_box(boxes, FRAME)

    assert best is not None
    assert best.frame_index == 2


def test_a_passage_without_boxes_has_no_photo() -> None:
    assert best_box((), FRAME) is None


def test_a_box_that_touches_an_edge_is_not_whole() -> None:
    assert not is_whole(BoundingBox(10, 300, 400, 300), FRAME)
    assert not is_whole(BoundingBox(300, 300, 400, 790), FRAME)
    assert is_whole(BoundingBox(300, 300, 400, 300), FRAME)


def test_the_source_has_the_format_of_the_photo_and_stays_inside_the_frame() -> None:
    left, top, width, height = source_rectangle(BoundingBox(300, 300, 600, 400), FRAME, (400, 212))

    assert width / height == pytest.approx(400 / 212, abs=0.02)
    assert left >= 0
    assert left + width <= FRAME[0]
    assert top >= 0
    assert top + height <= FRAME[1]


def test_a_tall_box_is_cut_around_the_upper_part_and_a_wide_box_around_the_center() -> None:
    tall = source_rectangle(BoundingBox(300, 100, 200, 800), FRAME, (400, 212))
    wide = source_rectangle(BoundingBox(100, 300, 1400, 200), FRAME, (400, 212))

    assert tall[1] < 100 + (800 - tall[3]) / 2 + 1
    assert wide[0] > 100


def test_resizing_keeps_a_flat_color_and_gives_the_size_asked() -> None:
    image = np.full((40, 80, 3), 90, dtype=np.uint8)

    smaller = resize(image, 20, 10)

    assert smaller.shape == (10, 20, 3)
    assert set(np.unique(smaller)) == {90}


def test_resizing_blends_neighbours() -> None:
    image = np.zeros((2, 2, 3), dtype=np.uint8)
    image[:, 1] = 200

    wider = resize(image, 3, 2)

    assert list(wider[0, :, 0]) == [0, 100, 200]


def test_the_photo_is_a_ppm_of_the_size_asked_with_the_pixels_of_the_box() -> None:
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    frame[300:700, 400:1000] = (10, 200, 30)

    photo = make_photo(frame, BoundingBox(400, 300, 600, 400), (399, 212))

    assert (photo.width, photo.height) == (399, 212)
    assert photo.ppm.startswith(b"P6 399 212 255\n")
    assert len(photo.ppm) == len(b"P6 399 212 255\n") + 399 * 212 * 3
    body = np.frombuffer(photo.ppm[len(b"P6 399 212 255\n") :], dtype=np.uint8).reshape(212, 399, 3)
    assert tuple(body[106, 200]) == (10, 200, 30)


def test_the_frame_wanted_is_found_and_the_reader_is_closed() -> None:
    closed: list[bool] = []

    def frames():  # type: ignore[no-untyped-def]
        try:
            for value in range(10):
                yield np.full((2, 2, 3), value, dtype=np.uint8)
        finally:
            closed.append(True)

    found = frame_at(frames(), 4)

    assert found is not None
    assert found[0, 0, 0] == 4
    assert closed == [True]


def test_a_frame_beyond_the_end_of_the_video_is_not_found() -> None:
    assert frame_at(iter([np.zeros((2, 2, 3), dtype=np.uint8)]), 5) is None
