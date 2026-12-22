import pytest

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import (
    AlignmentError,
    FrameTruth,
    ScenarioTruth,
    check_alignment,
    is_counted,
)

FRAMES = 5
WIDTH = 1920
HEIGHT = 1080
FRAME_RATE = 10.0


def truth(frames: int = FRAMES) -> ScenarioTruth:
    return ScenarioTruth("val01", "sunny", 10, WIDTH, HEIGHT, {}, tuple(FrameTruth({}, ()) for _ in range(frames)))


def test_a_vehicle_with_the_minimum_width_and_half_visible_counts() -> None:
    assert is_counted(Box(0, 0, 64, 40), 0.5)


def test_a_vehicle_one_pixel_narrower_does_not_count() -> None:
    assert not is_counted(Box(0, 0, 63, 40), 1.0)


def test_a_vehicle_slightly_less_than_half_visible_does_not_count() -> None:
    assert not is_counted(Box(0, 0, 200, 100), 0.49)


def test_a_video_with_the_same_frames_and_size_lines_up() -> None:
    check_alignment(truth(), WIDTH, HEIGHT, FRAMES, FRAME_RATE)


@pytest.mark.parametrize("decoded", [FRAMES - 1, FRAMES + 1])
def test_a_different_frame_count_is_refused(decoded: int) -> None:
    with pytest.raises(AlignmentError) as caught:
        check_alignment(truth(), WIDTH, HEIGHT, decoded, FRAME_RATE)

    assert caught.value.code == "frame_count"


def test_a_different_frame_size_is_refused() -> None:
    with pytest.raises(AlignmentError) as caught:
        check_alignment(truth(), 1280, 720, FRAMES, FRAME_RATE)

    assert caught.value.code == "frame_size"


def test_a_different_frame_rate_is_refused() -> None:
    with pytest.raises(AlignmentError) as caught:
        check_alignment(truth(), WIDTH, HEIGHT, FRAMES, 30.0)

    assert caught.value.code == "frame_rate"
