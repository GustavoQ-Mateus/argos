from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from argos.vision.domain.passage import Passage
from argos.vision.domain.video import VideoInfo

Matrix = npt.NDArray[np.float32]
Embeddings = Matrix


@dataclass(frozen=True, slots=True)
class ModelVersion:
    name: str
    version: str
    sha256: str | None = None
    precision: str | None = None


@dataclass(frozen=True, slots=True, eq=False)
class IndexedPassage:
    passage: Passage
    embeddings: Embeddings


@dataclass(frozen=True, slots=True)
class IndexedVideo:
    video: VideoInfo
    models: tuple[ModelVersion, ...]
    passages: tuple[IndexedPassage, ...]


@dataclass(frozen=True, slots=True)
class StageSeconds:
    read: float
    detect: float
    track: float
    crops: float
    observe: float


@dataclass(frozen=True, slots=True)
class ProcessResult:
    indexed: IndexedVideo
    frames: int
    seconds: StageSeconds
