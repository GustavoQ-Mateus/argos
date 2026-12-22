from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import Feature
from argos.vision.domain.records import Embeddings, IndexedVideo, Matrix, ModelVersion
from argos.vision.domain.video import Frame, VideoInfo

Probabilities = Mapping[Feature, Matrix]


@dataclass(frozen=True, slots=True, eq=False)
class CropReadings:
    probabilities: Probabilities
    embeddings: Embeddings


class FrameSource(Protocol):
    def info(self) -> VideoInfo: ...

    def frames(self) -> Iterator[Frame]: ...


class Detector(Protocol):
    @property
    def version(self) -> ModelVersion: ...

    def detect(self, frames: Sequence[Frame]) -> Sequence[Sequence[Detection]]: ...


class Tracker(Protocol):
    @property
    def version(self) -> ModelVersion: ...

    def update(self, detections: Sequence[Detection]) -> Sequence[TrackedDetection]: ...

    def reset(self) -> None: ...


class FeatureObserver(Protocol):
    @property
    def version(self) -> ModelVersion: ...

    def observe(self, crops: Sequence[Frame]) -> CropReadings: ...


class PassageIndex(Protocol):
    def save(self, indexed: IndexedVideo) -> None: ...

    def load(self) -> tuple[IndexedVideo, ...]: ...
