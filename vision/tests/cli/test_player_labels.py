from argos.cli.player.geometry import Geometry, video_rectangle
from argos.cli.player.labels import overlaps, place_label, suspect_area, suspect_label_origin
from argos.vision import BoundingBox

VIDEO = video_rectangle(Geometry((1920, 1080)).video_area, (1920, 1080))
SCALE = 0.79
SIZE = (120, 25)


def test_a_label_goes_above_the_left_corner_of_the_box_when_there_is_room() -> None:
    box = BoundingBox(400, 300, 200, 150)

    assert place_label(box, SIZE, VIDEO, SCALE, []) == (399, 300 - 25 - 4)


def test_a_label_that_collides_goes_to_the_next_of_the_four_positions() -> None:
    box = BoundingBox(400, 300, 200, 150)
    first = (399, 271, 450, 271 + 25)

    placed = place_label(box, SIZE, VIDEO, SCALE, [first])

    assert placed is not None
    assert placed[0] == 600 - 120 + 1
    assert placed[1] == 271


def test_a_label_goes_below_the_box_when_both_places_above_are_taken() -> None:
    box = BoundingBox(400, 300, 200, 150)
    blocked = [(380, 260, 700, 296)]

    placed = place_label(box, SIZE, VIDEO, SCALE, blocked)

    assert placed is not None
    assert placed[1] == 450 + 4


def test_a_label_with_no_free_position_is_dropped_and_the_box_stays() -> None:
    box = BoundingBox(400, 300, 200, 150)
    blocked = [(0, 0, 1520, 900)]

    assert place_label(box, SIZE, VIDEO, SCALE, blocked) is None


def test_a_box_too_small_for_a_label_gets_none() -> None:
    assert place_label(BoundingBox(400, 300, 20, 20), SIZE, VIDEO, SCALE, []) is None


def test_a_label_stays_inside_the_video_at_the_left_and_at_the_right() -> None:
    at_left = place_label(BoundingBox(0, 300, 200, 150), SIZE, VIDEO, SCALE, [])
    at_right = place_label(BoundingBox(1400, 300, 118, 150), SIZE, VIDEO, SCALE, [])

    assert at_left is not None
    assert at_left[0] >= VIDEO.left
    assert at_right is not None
    assert at_right[0] + SIZE[0] <= VIDEO.right


def test_a_label_for_a_box_at_the_top_of_the_video_goes_inside_it() -> None:
    placed = place_label(BoundingBox(400, 50, 200, 150), SIZE, VIDEO, SCALE, [])

    assert placed is not None
    assert placed[1] >= VIDEO.top


def test_the_label_of_the_suspect_goes_below_its_box_and_inside_the_video() -> None:
    origin = suspect_label_origin(BoundingBox(400, 300, 200, 150), SIZE, VIDEO, SCALE)
    low = suspect_label_origin(BoundingBox(400, 700, 200, 150), SIZE, VIDEO, SCALE)

    assert origin[1] > 450
    assert low[1] + SIZE[1] <= VIDEO.bottom


def test_the_area_of_the_suspect_covers_the_cargo_above_the_box_and_the_label_below() -> None:
    box = BoundingBox(400, 300, 200, 150)

    left, top, right, bottom = suspect_area(box, 1.0)

    assert top < 300 - 0.3 * 150
    assert bottom > 450 + 40
    assert left < 400
    assert right > 600


def test_areas_that_only_touch_do_not_overlap() -> None:
    assert not overlaps((0, 0, 10, 10), (10, 0, 20, 10))
    assert overlaps((0, 0, 10, 10), (9, 9, 20, 20))
