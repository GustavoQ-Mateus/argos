from argos.cli.player.timeline import activity_columns, box_for_frame, clock, track_by_frame
from argos.vision import BoundingBox, TrackedBox


def tracked(frame_index: int, left: float) -> TrackedBox:
    return TrackedBox(frame_index, frame_index / 10, BoundingBox(left, 0, 10, 10), 0.9)


BOXES = (tracked(4, 40), tracked(5, 50), tracked(8, 80))


def test_the_box_of_the_frame_is_the_one_with_that_frame_index() -> None:
    assert box_for_frame(BOXES, 5) == tracked(5, 50)
    assert box_for_frame(BOXES, 8) == tracked(8, 80)


def test_a_frame_between_two_boxes_keeps_the_previous_one() -> None:
    assert box_for_frame(BOXES, 6) == tracked(5, 50)
    assert box_for_frame(BOXES, 7) == tracked(5, 50)


def test_a_frame_before_the_passage_or_after_it_has_no_box() -> None:
    assert box_for_frame(BOXES, 3) is None
    assert box_for_frame(BOXES, 9) is None


def test_a_passage_without_boxes_never_has_one() -> None:
    assert box_for_frame((), 0) is None


def test_the_boxes_of_a_passage_may_come_in_any_order() -> None:
    assert box_for_frame((tracked(8, 80), tracked(4, 40), tracked(5, 50)), 5) == tracked(5, 50)


def test_the_clock_shows_whole_minutes_and_seconds() -> None:
    assert clock(0) == "00:00"
    assert clock(15.8) == "00:15"
    assert clock(75.2) == "01:15"
    assert clock(-3) == "00:00"


def test_a_column_counts_the_passages_that_cross_its_half_second() -> None:
    columns = activity_columns([(0.0, 1.0), (0.4, 1.2), (2.0, 3.0)], (2.0, 3.0), 3.0)

    assert [count for count, _ in columns] == [2, 2, 1, 0, 1, 1]
    assert [suspect for _, suspect in columns] == [False, False, False, False, True, True]


def test_a_passage_that_only_touches_a_column_does_not_count_in_it() -> None:
    columns = activity_columns([(0.0, 0.5)], (9.0, 9.5), 1.0)

    assert [count for count, _ in columns] == [1, 0]


def test_a_video_has_at_least_one_column() -> None:
    assert len(activity_columns([], (0.0, 0.0), 0.0)) == 1


def test_a_track_keeps_its_last_box_over_the_frames_without_a_detection() -> None:
    track = track_by_frame((tracked(2, 20), tracked(5, 50)))

    assert sorted(track) == [2, 3, 4, 5]
    assert track[4] == tracked(2, 20)
    assert track[5] == tracked(5, 50)


def test_a_passage_without_boxes_has_an_empty_track() -> None:
    assert track_by_frame(()) == {}
