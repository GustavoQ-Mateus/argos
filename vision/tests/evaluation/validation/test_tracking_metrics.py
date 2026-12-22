import math

import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.tracking_metrics import TrackingFrame, score_tracking

VEHICLE = Box(100, 100, 10, 10)
ELSEWHERE = Box(500, 500, 10, 10)
SIX_TENTHS = Box(100, 100, 6, 10)
ALPHA_STEPS = 19
STEPS_UP_TO_SIX_TENTHS = 12
REFERENCE_PRECISION = 1e-6
REFERENCE_HOTA = 0.469723
REFERENCE_DETECTION = 0.477346
REFERENCE_ASSOCIATION = 0.475276


def frame(truths: dict[str, Box], tracks: dict[str, Box], ignored: tuple[Box, ...] = ()) -> TrackingFrame:
    return TrackingFrame(truths=truths, ignored=ignored, tracks=tracks)


def following(track_ids: list[str | None]) -> list[TrackingFrame]:
    return [frame({"a": VEHICLE}, {} if track is None else {track: VEHICLE}) for track in track_ids]


def test_a_track_that_follows_the_vehicle_all_the_way_scores_one() -> None:
    counts = score_tracking(following(["x", "x", "x"]))

    assert counts.hota == pytest.approx(1.0)
    assert counts.detection_accuracy == pytest.approx(1.0)
    assert counts.association_accuracy == pytest.approx(1.0)
    assert counts.identity_switches == 0
    assert counts.fragmentations == 0


def test_a_track_that_changes_identity_halfway_halves_the_association() -> None:
    counts = score_tracking(following(["x", "x", "y", "y"]))

    assert counts.detection_accuracy == pytest.approx(1.0)
    assert counts.association_accuracy == pytest.approx(0.5)
    assert counts.hota == pytest.approx(math.sqrt(0.5))
    assert counts.identity_switches == 1
    assert counts.fragmentations == 0


def test_losing_the_vehicle_for_half_of_its_frames_halves_both_parts() -> None:
    counts = score_tracking(following(["x", "x", None, None]))

    assert counts.detection_accuracy == pytest.approx(0.5)
    assert counts.association_accuracy == pytest.approx(0.5)
    assert counts.hota == pytest.approx(0.5)
    assert counts.fragmentations == 0


def test_losing_and_finding_the_vehicle_again_counts_one_fragmentation() -> None:
    counts = score_tracking(following(["x", None, "x"]))

    assert counts.detection_accuracy == pytest.approx(2 / 3)
    assert counts.association_accuracy == pytest.approx(2 / 3)
    assert counts.hota == pytest.approx(2 / 3)
    assert counts.fragmentations == 1
    assert counts.identity_switches == 0


def test_changing_identity_after_a_gap_counts_the_switch() -> None:
    counts = score_tracking(following(["x", None, "y"]))

    assert counts.identity_switches == 1


def test_a_track_over_nothing_lowers_only_the_detection_part() -> None:
    frames = [frame({"a": VEHICLE}, {"x": VEHICLE, "z": ELSEWHERE}) for _ in range(2)]

    counts = score_tracking(frames)

    assert counts.detection_accuracy == pytest.approx(0.5)
    assert counts.association_accuracy == pytest.approx(1.0)
    assert counts.hota == pytest.approx(math.sqrt(0.5))


def test_a_track_over_an_ignored_box_is_not_a_false_positive() -> None:
    frames = [frame({"a": VEHICLE}, {"x": VEHICLE, "z": ELSEWHERE}, ignored=(ELSEWHERE,)) for _ in range(2)]

    counts = score_tracking(frames)

    assert counts.hota == pytest.approx(1.0)


def test_a_track_on_the_vehicle_stays_even_when_an_ignored_box_overlaps_it() -> None:
    frames = [frame({"a": VEHICLE}, {"x": VEHICLE}, ignored=(VEHICLE,))]

    counts = score_tracking(frames)

    assert counts.hota == pytest.approx(1.0)


def test_a_box_that_overlaps_six_tenths_counts_only_for_the_strictness_up_to_six_tenths() -> None:
    counts = score_tracking([frame({"a": VEHICLE}, {"x": SIX_TENTHS})])

    assert counts.hota == pytest.approx(STEPS_UP_TO_SIX_TENTHS / ALPHA_STEPS)


def test_two_vehicles_are_matched_one_to_one() -> None:
    other = Box(300, 100, 10, 10)
    frames = [frame({"a": VEHICLE, "b": other}, {"x": VEHICLE, "y": other}) for _ in range(3)]

    counts = score_tracking(frames)

    assert counts.hota == pytest.approx(1.0)


def test_swapped_tracks_between_two_vehicles_count_the_switches() -> None:
    other = Box(300, 100, 10, 10)
    frames = [frame({"a": VEHICLE, "b": other}, {"x": VEHICLE, "y": other}) for _ in range(2)]
    frames += [frame({"a": VEHICLE, "b": other}, {"y": VEHICLE, "x": other}) for _ in range(2)]

    counts = score_tracking(frames)

    assert counts.identity_switches == 2
    assert counts.association_accuracy == pytest.approx(1 / 3)


def test_two_sequences_are_combined_weighted_by_their_matches() -> None:
    perfect = score_tracking(following(["x", "x"]))
    split = score_tracking(following(["x", "x", "y", "y"]))

    combined = perfect.plus(split)

    assert combined.association_accuracy == pytest.approx(4 / 6)
    assert combined.detection_accuracy == pytest.approx(1.0)
    assert combined.hota == pytest.approx(math.sqrt(4 / 6))
    assert combined.identity_switches == 1


def test_frames_without_vehicles_or_tracks_score_zero() -> None:
    counts = score_tracking([frame({}, {})])

    assert counts.hota == 0.0


REFERENCE_FRAMES = 8


def reference_frames() -> list[TrackingFrame]:
    frames: list[TrackingFrame] = []
    for moment in range(REFERENCE_FRAMES):
        truths = {"a": Box(10 * moment, 0, 40, 40), "b": Box(300, 10 * moment, 40, 40)}
        tracks: dict[str, Box] = {}
        tracks["first" if moment < 4 else "second"] = Box(10 * moment + (5 if moment < 4 else 8), 0, 40, 40)
        if moment < 6:
            tracks["third"] = Box(300, 10 * moment + 6, 40, 40)
        if 2 <= moment <= 4:
            tracks["false"] = Box(600, 600, 40, 40)
        if moment >= 3:
            truths["c"] = Box(100, 200, 40, 40)
        if moment >= 5:
            tracks["fourth"] = Box(100, 212, 40, 40)
        frames.append(TrackingFrame(truths=truths, ignored=(), tracks=tracks))
    return frames


def test_a_fixed_sequence_scores_what_the_reference_implementation_scores() -> None:
    counts = score_tracking(reference_frames())

    assert counts.hota == pytest.approx(REFERENCE_HOTA, abs=REFERENCE_PRECISION)
    assert counts.detection_accuracy == pytest.approx(REFERENCE_DETECTION, abs=REFERENCE_PRECISION)
    assert counts.association_accuracy == pytest.approx(REFERENCE_ASSOCIATION, abs=REFERENCE_PRECISION)
