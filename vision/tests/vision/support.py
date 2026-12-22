from collections.abc import Callable, Iterator, Mapping, Sequence

import numpy as np

from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import BodyStyle, BoundingBox, Color, Feature
from argos.vision.domain.limits import Limits
from argos.vision.domain.ports import CropReadings
from argos.vision.domain.records import ModelVersion
from argos.vision.domain.video import Frame, VideoInfo

EMBEDDING_SIZE = 4
FRAME_WIDTH = 640
FRAME_HEIGHT = 360


def limits(**changes: float) -> Limits:
    values: dict[str, float] = {
        "track_close_delay_seconds": 1.0,
        "min_track_frames": 3,
        "border_margin_pixels": 4,
        "min_crop_width_pixels": 40,
        "min_crop_interval_seconds": 0.5,
        "type_confidence": 0.5,
        "body_style_confidence": 0.5,
        "color_confidence": 0.5,
        "cargo_confidence": 0.5,
    }
    values.update(changes)
    return Limits(
        track_close_delay_seconds=values["track_close_delay_seconds"],
        min_track_frames=int(values["min_track_frames"]),
        border_margin_pixels=int(values["border_margin_pixels"]),
        min_crop_width_pixels=int(values["min_crop_width_pixels"]),
        min_crop_interval_seconds=values["min_crop_interval_seconds"],
        type_confidence=values["type_confidence"],
        body_style_confidence=values["body_style_confidence"],
        color_confidence=values["color_confidence"],
        cargo_confidence=values["cargo_confidence"],
    )


def blank_frame() -> Frame:
    return np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)


def noisy_frame(seed: int) -> Frame:
    return np.random.default_rng(seed).integers(0, 256, (FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)


def box(left: float = 100.0, top: float = 100.0, width: float = 80.0, height: float = 50.0) -> BoundingBox:
    return BoundingBox(left, top, width, height)


class FakeObserver:
    def __init__(self, probabilities: Mapping[Feature, Sequence[float]] | None = None) -> None:
        self.calls: list[int] = []
        self._probabilities = probabilities or {
            Feature.BODY_STYLE: [0.0, 0.0, 0.0, 0.0, 1.0][: len(BodyStyle)],
            Feature.COLOR: [1.0] + [0.0] * (len(Color) - 1),
            Feature.CARGO: [1.0, 0.0],
        }

    @property
    def version(self) -> ModelVersion:
        return ModelVersion("fake-observer", "1")

    def observe(self, crops: Sequence[Frame]) -> CropReadings:
        self.calls.append(len(crops))
        count = len(crops)
        probabilities = {
            feature: np.tile(np.array(values, dtype=np.float32), (count, 1))
            for feature, values in self._probabilities.items()
        }
        return CropReadings(probabilities, np.ones((count, EMBEDDING_SIZE), dtype=np.float32))


class FakeSource:
    def __init__(self, frame_count: int, frames_per_second: float = 10.0) -> None:
        self.frame_count = frame_count
        self._frames_per_second = frames_per_second
        self.frames_given = 0

    def info(self) -> VideoInfo:
        return VideoInfo("camera-0", "video.webm", self._frames_per_second, FRAME_WIDTH, FRAME_HEIGHT, 6.0)

    def frames(self) -> Iterator[Frame]:
        for index in range(self.frame_count):
            self.frames_given += 1
            yield noisy_frame(index)


class FakeDetector:
    def __init__(self, script: Callable[[int], Sequence[Detection]]) -> None:
        self._script = script
        self.batch_sizes: list[int] = []
        self._seen = 0

    @property
    def version(self) -> ModelVersion:
        return ModelVersion("fake-detector", "1")

    def detect(self, frames: Sequence[Frame]) -> Sequence[Sequence[Detection]]:
        self.batch_sizes.append(len(frames))
        found = [self._script(self._seen + offset) for offset in range(len(frames))]
        self._seen += len(frames)
        return found


class FakeTracker:
    def __init__(self) -> None:
        self.resets = 0

    @property
    def version(self) -> ModelVersion:
        return ModelVersion("fake-tracker", "1")

    def reset(self) -> None:
        self.resets += 1

    def update(self, detections: Sequence[Detection]) -> Sequence[TrackedDetection]:
        return [TrackedDetection(index, detection) for index, detection in enumerate(detections)]


class StepClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 1.0
        return self.now
