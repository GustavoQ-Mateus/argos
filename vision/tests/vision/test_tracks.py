from tests.vision.support import box, limits

from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import VehicleType
from argos.vision.domain.tracks import TrackBook, form_passage, is_passage


def seen(track_id: int, vehicle_type: VehicleType = VehicleType.CAR) -> TrackedDetection:
    return TrackedDetection(track_id, Detection(box(), 0.9, vehicle_type))


def test_detections_with_the_same_identity_go_to_the_same_track() -> None:
    book = TrackBook(limits())

    first = book.add(seen(7), 0, 0.0)
    second = book.add(seen(7), 1, 0.1)

    assert first is second
    assert [tracked.frame_index for tracked in first.boxes] == [0, 1]
    assert first.boxes[1].time_seconds == 0.1


def test_different_identities_make_different_tracks() -> None:
    book = TrackBook(limits())

    assert book.add(seen(1), 0, 0.0) is not book.add(seen(2), 0, 0.0)


def test_a_track_is_closed_only_after_the_delay_without_detections() -> None:
    book = TrackBook(limits(track_close_delay_seconds=1.0))
    book.add(seen(1), 0, 0.0)

    assert book.close_stale(1.0) == []
    closed = book.close_stale(1.1)

    assert [track.track_id for track in closed] == [1]
    assert book.close_stale(5.0) == []


def test_an_identity_that_comes_back_after_closing_opens_a_new_track() -> None:
    book = TrackBook(limits(track_close_delay_seconds=1.0))
    first = book.add(seen(1), 0, 0.0)
    book.close_stale(2.0)

    second = book.add(seen(1), 30, 3.0)

    assert second is not first
    assert second.first_frame_index == 30


def test_closing_all_returns_every_open_track_in_order_of_identity() -> None:
    book = TrackBook(limits())
    book.add(seen(5), 0, 0.0)
    book.add(seen(2), 0, 0.0)

    assert [track.track_id for track in book.close_all()] == [2, 5]
    assert book.close_all() == []


def test_a_track_shorter_than_the_minimum_does_not_become_a_passage() -> None:
    rules = limits(min_track_frames=3)
    book = TrackBook(rules)
    book.add(seen(1), 0, 0.0)
    book.add(seen(1), 1, 0.1)
    book.add(seen(2), 0, 0.0)
    for index in range(3):
        book.add(seen(2), index, index * 0.1)

    long_enough = [track.track_id for track in book.close_all() if is_passage(track, rules)]

    assert long_enough == [2]


def test_a_passage_takes_its_times_boxes_and_a_unique_identity_from_the_track() -> None:
    book = TrackBook(limits())
    tracks = [book.add(seen(9), 10 + index, 1.0 + index * 0.1) for index in range(4)]

    passage = form_passage("camera-0", tracks[-1], ())

    assert passage.passage_id == "camera-0-9-10"
    assert passage.camera_id == "camera-0"
    assert passage.track_id == "9"
    assert passage.start_seconds == 1.0
    assert passage.end_seconds == 1.0 + 3 * 0.1
    assert len(passage.boxes) == 4
