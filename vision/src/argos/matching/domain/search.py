from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy as np

from argos.matching.domain.ports import PassageSource, TextEncoder, Vector
from argos.matching.domain.query import MASK_CHARACTER, ParsedQuery, parse_query
from argos.matching.domain.ranking import Candidate, rank
from argos.vision import IndexedPassage, IndexedVideo, ModelVersion, VideoInfo

MINIMUM_LIMIT = 1


class Aggregation(StrEnum):
    MAX = "max"
    MEAN = "mean"


class SearchError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class SearchParameters:
    aggregation: Aggregation
    candidate_limit: int | None


@dataclass(frozen=True, slots=True)
class SearchOutcome:
    parsed: ParsedQuery
    candidates: tuple[Candidate, ...]
    videos: tuple[VideoInfo, ...]
    models: tuple[ModelVersion, ...]


AGGREGATORS: dict[Aggregation, Callable[[Vector], float]] = {
    Aggregation.MAX: lambda similarities: float(similarities.max()),
    Aggregation.MEAN: lambda similarities: float(similarities.mean()),
}


def search(
    text: str, sources: Sequence[PassageSource], encoder: TextEncoder, parameters: SearchParameters
) -> SearchOutcome:
    if parameters.candidate_limit is not None and parameters.candidate_limit < MINIMUM_LIMIT:
        raise SearchError(f"the limit of candidates must be at least {MINIMUM_LIMIT}")
    parsed = parse_query(text)
    videos = tuple(video for source in sources for video in source.load())
    require_one_index_per_camera(videos)
    for video in videos:
        require_same_text_model(video, encoder.version)
    entries = tuple(entry for video in videos for entry in video.passages)
    require_distinct(entries)
    similarities = similarities_of(parsed, entries, encoder, parameters.aggregation)
    ranked = rank(parsed.requested, [entry.passage for entry in entries], similarities)
    limit = parameters.candidate_limit
    candidates = ranked if limit is None else ranked[:limit]
    return SearchOutcome(parsed, candidates, tuple(video.video for video in videos), models_of(videos))


def require_same_text_model(video: IndexedVideo, wanted: ModelVersion) -> None:
    for model in video.models:
        if (model.name, model.version, model.sha256) == (wanted.name, wanted.version, wanted.sha256):
            return
    raise SearchError(f"the index of {video.video.camera_id} was made with another text model")


def require_one_index_per_camera(videos: Sequence[IndexedVideo]) -> None:
    cameras: set[str] = set()
    for video in videos:
        camera = video.video.camera_id
        if camera in cameras:
            raise SearchError(f"the camera {camera} is in more than one index, pick one with --index")
        cameras.add(camera)


def require_distinct(entries: Sequence[IndexedPassage]) -> None:
    names = [entry.passage.passage_id for entry in entries]
    if len(names) != len(set(names)):
        raise SearchError("a passage appears twice in the indexes")


def similarities_of(
    parsed: ParsedQuery, entries: Sequence[IndexedPassage], encoder: TextEncoder, aggregation: Aggregation
) -> dict[str, float]:
    if not parsed.masked_text.replace(MASK_CHARACTER, "").strip():
        return {}
    wanted = unit(encoder.encode(parsed.masked_text))
    similarities: dict[str, float] = {}
    for entry in entries:
        if len(entry.embeddings) == 0:
            continue
        if entry.embeddings.shape[1] != wanted.shape[0]:
            raise SearchError("the text and the crops have vectors of different size")
        crops = units(entry.embeddings)
        similarities[entry.passage.passage_id] = AGGREGATORS[aggregation](crops @ wanted)
    return similarities


def unit(vector: Vector) -> Vector:
    return units(vector.reshape(1, -1))[0]


def units(vectors: Vector) -> Vector:
    lengths = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.all(lengths > 0):
        raise SearchError("a vector with no length cannot be compared")
    return (vectors / lengths).astype(np.float32)


def models_of(videos: Sequence[IndexedVideo]) -> tuple[ModelVersion, ...]:
    models: list[ModelVersion] = []
    for video in videos:
        models += [model for model in video.models if model not in models]
    return tuple(models)
