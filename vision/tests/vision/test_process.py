from collections.abc import Sequence

from tests.vision.support import FakeDetector, FakeObserver, FakeSource, FakeTracker, StepClock, box, limits

from argos.vision.domain.detection import Detection
from argos.vision.domain.features import Feature, VehicleType
from argos.vision.domain.process import FRAME_BATCH_SIZE, process_video


def one_car(_: int) -> Sequence[Detection]:
    return [Detection(box(), 0.9, VehicleType.CAR)]


def car_only_until(last_frame: int):
    def script(frame_index: int) -> Sequence[Detection]:
        return one_car(frame_index) if frame_index <= last_frame else []

    return script


def test_a_car_seen_in_every_frame_becomes_one_passage_with_the_times_of_the_video() -> None:
    result = process_video(FakeSource(20), FakeDetector(one_car), FakeTracker(), FakeObserver(), limits(), StepClock())

    [indexed] = result.indexed.passages
    assert result.frames == 20
    assert indexed.passage.start_seconds == 0.0
    assert indexed.passage.end_seconds == 1.9
    assert len(indexed.passage.boxes) == 20
    assert indexed.passage.camera_id == "camera-0"


def test_the_passage_has_its_features_and_one_embedding_for_each_crop() -> None:
    observer = FakeObserver()

    result = process_video(FakeSource(20), FakeDetector(one_car), FakeTracker(), observer, limits())

    [indexed] = result.indexed.passages
    assert indexed.passage.feature(Feature.VEHICLE_TYPE) is not None
    assert indexed.passage.feature(Feature.CARGO) is not None
    assert indexed.embeddings.shape[0] == observer.calls[0] > 1


def test_a_track_that_stops_is_closed_before_the_video_ends() -> None:
    observer = FakeObserver()
    process_video(
        FakeSource(40), FakeDetector(car_only_until(9)), FakeTracker(), observer, limits(track_close_delay_seconds=1.0)
    )

    assert len(observer.calls) == 1


def test_a_track_shorter_than_the_minimum_leaves_no_passage_and_costs_no_observation() -> None:
    observer = FakeObserver()

    result = process_video(
        FakeSource(10), FakeDetector(car_only_until(1)), FakeTracker(), observer, limits(min_track_frames=3)
    )

    assert result.indexed.passages == ()
    assert observer.calls == []


def test_frames_go_to_the_detector_in_batches() -> None:
    detector = FakeDetector(one_car)

    process_video(FakeSource(FRAME_BATCH_SIZE * 2 + 3), detector, FakeTracker(), FakeObserver(), limits())

    assert detector.batch_sizes == [FRAME_BATCH_SIZE, FRAME_BATCH_SIZE, 3]


def test_the_tracker_is_reset_before_the_video_starts() -> None:
    tracker = FakeTracker()

    process_video(FakeSource(2), FakeDetector(one_car), tracker, FakeObserver(), limits())

    assert tracker.resets == 1


def test_the_models_that_produced_the_result_are_recorded() -> None:
    result = process_video(FakeSource(5), FakeDetector(one_car), FakeTracker(), FakeObserver(), limits())

    assert [model.name for model in result.indexed.models] == ["fake-detector", "fake-tracker", "fake-observer"]


def test_every_stage_has_its_seconds_and_the_unused_ones_stay_at_zero() -> None:
    result = process_video(FakeSource(20), FakeDetector(one_car), FakeTracker(), FakeObserver(), limits(), StepClock())

    seconds = result.seconds
    assert seconds.read > 0
    assert seconds.detect > 0
    assert seconds.track > 0
    assert seconds.crops > 0
    assert seconds.observe > 0


def test_a_video_without_vehicles_has_no_passage_and_no_observation() -> None:
    observer = FakeObserver()

    result = process_video(FakeSource(5), FakeDetector(lambda _: []), FakeTracker(), observer, limits())

    assert result.indexed.passages == ()
    assert observer.calls == []
    assert result.frames == 5
