from collections.abc import Sequence

from argos.vision.domain.detection import Detection
from argos.vision.domain.records import ModelVersion
from argos.vision.domain.video import Frame


class RecordingExhaustedError(Exception):
    def __init__(self) -> None:
        super().__init__("the recording has fewer frames than the video asked for")


def above_threshold(detections: Sequence[Detection], threshold: float) -> list[Detection]:
    return [found for found in detections if found.confidence > threshold]


class RecordedDetector:
    def __init__(
        self, recorded: Sequence[Sequence[Detection]], recorded_version: ModelVersion, threshold: float
    ) -> None:
        self._recorded = recorded
        self._version = recorded_version
        self._threshold = threshold
        self._next_frame = 0

    @property
    def version(self) -> ModelVersion:
        return self._version

    def detect(self, frames: Sequence[Frame]) -> Sequence[Sequence[Detection]]:
        end = self._next_frame + len(frames)
        if end > len(self._recorded):
            raise RecordingExhaustedError
        taken = self._recorded[self._next_frame : end]
        self._next_frame = end
        return [above_threshold(detections, self._threshold) for detections in taken]
