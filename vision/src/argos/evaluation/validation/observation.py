import hashlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, Self

import numpy as np

from argos.evaluation.domain.validation.passage_quality import PassageTrace
from argos.evaluation.validation.tracking import TrackedFrames, trace_of
from argos.vision.domain.limits import Limits
from argos.vision.domain.observation import Observation, observe_track
from argos.vision.domain.ports import CropReadings, FeatureObserver
from argos.vision.domain.records import Matrix, ModelVersion
from argos.vision.domain.tracks import Track, TrackBook, is_passage
from argos.vision.domain.video import Frame

KEY_BYTES = 16


class EmbeddingObserver(Protocol):
    @property
    def version(self) -> ModelVersion: ...

    def embed(self, crops: Sequence[Frame]) -> Matrix: ...

    def readings_of(self, embeddings: Matrix) -> CropReadings: ...


@dataclass(frozen=True, slots=True, eq=False)
class ObservedPassage:
    trace: PassageTrace
    observation: Observation


class CachedObserver:
    def __init__(self, inner: EmbeddingObserver, cache: dict[bytes, Matrix] | None = None) -> None:
        self._inner = inner
        self._cache: dict[bytes, Matrix] = {} if cache is None else cache
        self.embedded = 0

    @property
    def version(self) -> ModelVersion:
        return self._inner.version

    @property
    def cached(self) -> int:
        return len(self._cache)

    def using(self, inner: EmbeddingObserver) -> Self:
        return type(self)(inner, self._cache)

    def observe(self, crops: Sequence[Frame]) -> CropReadings:
        keys = [crop_key(crop) for crop in crops]
        missing = [position for position, key in enumerate(keys) if key not in self._cache]
        if missing:
            fresh = self._inner.embed([crops[position] for position in missing])
            self.embedded += len(missing)
            for position, vector in zip(missing, fresh, strict=True):
                self._cache[keys[position]] = vector
        return self._inner.readings_of(np.stack([self._cache[key] for key in keys]))


def crop_key(crop: Frame) -> bytes:
    digest = hashlib.blake2b(digest_size=KEY_BYTES)
    digest.update(str(crop.shape).encode("ascii"))
    digest.update(crop.tobytes())
    return digest.digest()


def observe_variants[Key](
    frames: Iterable[Frame],
    tracked: TrackedFrames,
    variants: Mapping[Key, Limits],
    observer: FeatureObserver,
    frames_per_second: float,
    camera_id: str,
) -> dict[Key, list[ObservedPassage]]:
    books = {key: TrackBook(limits) for key, limits in variants.items()}
    observed: dict[Key, list[ObservedPassage]] = {key: [] for key in variants}
    for frame_index, (frame, detections) in enumerate(zip(frames, tracked, strict=True)):
        time_seconds = frame_index / frames_per_second
        for key, book in books.items():
            for found in detections:
                track = book.add(found, frame_index, time_seconds)
                track.selector.consider(frame, found.detection.box, frame_index, time_seconds)
            observed[key] += _observed(book.close_stale(time_seconds), variants[key], observer, camera_id)
    for key, book in books.items():
        observed[key] += _observed(book.close_all(), variants[key], observer, camera_id)
    return observed


def _observed(
    tracks: Sequence[Track], limits: Limits, observer: FeatureObserver, camera_id: str
) -> list[ObservedPassage]:
    return [
        ObservedPassage(trace_of(track, camera_id), observe_track(track, observer, limits))
        for track in tracks
        if is_passage(track, limits)
    ]
