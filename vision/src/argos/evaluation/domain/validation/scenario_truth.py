from collections.abc import Mapping
from dataclasses import dataclass

from argos.evaluation.domain.validation.box import Box

MINIMUM_WIDTH_PIXELS = 64
MINIMUM_VISIBLE_SHARE = 0.5


class AlignmentError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"video and ground truth do not line up: {code}")


@dataclass(frozen=True, slots=True)
class VehicleTruth:
    identity: str
    vehicle_type: str
    body_style: str | None
    color: str | None
    cargo: bool
    large: bool
    role: str


@dataclass(frozen=True, slots=True)
class FrameTruth:
    counted: Mapping[str, Box]
    ignored: tuple[Box, ...]


@dataclass(frozen=True, slots=True)
class ScenarioTruth:
    name: str
    weather: str
    frames_per_second: int
    width: int
    height: int
    vehicles: Mapping[str, VehicleTruth]
    frames: tuple[FrameTruth, ...]


def is_counted(box: Box, visible_share: float) -> bool:
    return box.width >= MINIMUM_WIDTH_PIXELS and visible_share >= MINIMUM_VISIBLE_SHARE


def check_alignment(
    truth: ScenarioTruth, video_width: int, video_height: int, decoded_frames: int, video_frames_per_second: float
) -> None:
    if decoded_frames != len(truth.frames):
        raise AlignmentError("frame_count")
    if (video_width, video_height) != (truth.width, truth.height):
        raise AlignmentError("frame_size")
    if video_frames_per_second != truth.frames_per_second:
        raise AlignmentError("frame_rate")
