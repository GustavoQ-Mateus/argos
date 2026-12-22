from typing import Protocol

import numpy as np
import numpy.typing as npt

from argos.vision import IndexedVideo, ModelVersion

Vector = npt.NDArray[np.float32]


class PassageSource(Protocol):
    def load(self) -> tuple[IndexedVideo, ...]: ...


class TextEncoder(Protocol):
    @property
    def version(self) -> ModelVersion: ...

    def encode(self, text: str) -> Vector: ...
