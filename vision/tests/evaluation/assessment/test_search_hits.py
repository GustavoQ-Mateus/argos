from collections.abc import Mapping

import numpy as np

from argos.evaluation.assessment.search_hits import MethodRanks, rank_target
from argos.matching.domain.search import Aggregation
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    IndexedPassage,
    IndexedVideo,
    ModelVersion,
    ObservedFeature,
    Passage,
    TrackedBox,
    VehicleType,
    VideoInfo,
)

TEXT_MODEL = ModelVersion("siglip2", "base", "a" * 64, "fp16")


class FakeEncoder:
    version = TEXT_MODEL

    def encode(self, text: str) -> np.ndarray:
        return np.array([1.0, 0.0], dtype=np.float32)


class Source:
    def __init__(self, video: IndexedVideo) -> None:
        self._video = video

    def load(self) -> tuple[IndexedVideo, ...]:
        return (self._video,)


def passage(
    name: str, color: Color, cargo: bool, confidence: float, similarity_angle: tuple[float, float]
) -> IndexedPassage:
    features = (
        ObservedFeature.observed(Feature.VEHICLE_TYPE, VehicleType.CAR, confidence),
        ObservedFeature.observed(Feature.BODY_STYLE, BodyStyle.SUV, confidence),
        ObservedFeature.observed(Feature.COLOR, color, confidence),
        ObservedFeature.observed(Feature.CARGO, cargo, confidence),
    )
    boxes = (TrackedBox(0, 0.0, BoundingBox(10, 20, 100, 60), 0.9),)
    return IndexedPassage(
        Passage(name, "cam0", name, 0.0, 1.0, boxes, features),
        np.array([similarity_angle], dtype=np.float32),
    )


def source_of(*passages: IndexedPassage) -> Source:
    info = VideoInfo("cam0", "scenarios/eval01/video.webm", 10.0, 1920, 1080, 60.0)
    return Source(IndexedVideo(info, (TEXT_MODEL,), passages))


IDENTITIES: Mapping[str, str | None] = {
    "p-target": "vehicle-01",
    "p-same": "vehicle-02",
    "p-other": "vehicle-03",
    "p-target-again": "vehicle-01",
    "p-lost": None,
}


def ranks(source: Source, limit: int = 5) -> MethodRanks:
    return rank_target(
        "SUV cinza com carga no teto", [source], FakeEncoder(), Aggregation.MAX, limit, IDENTITIES, "vehicle-01"
    )


def test_the_search_beats_the_two_simple_references_when_only_the_whole_request_finds_the_target() -> None:
    source = source_of(
        passage("p-target", Color.GRAY, True, 0.9, (0.6, 0.8)),
        passage("p-same", Color.GRAY, False, 0.95, (1.0, 0.0)),
        passage("p-other", Color.RED, True, 0.9, (0.9, 0.436)),
    )

    assert ranks(source) == MethodRanks(search=1, features_only=2, text_only=3)


def test_the_rank_is_that_of_the_first_passage_of_the_target() -> None:
    source = source_of(
        passage("p-same", Color.GRAY, False, 0.95, (1.0, 0.0)),
        passage("p-target-again", Color.GRAY, True, 0.9, (0.6, 0.8)),
        passage("p-target", Color.GRAY, True, 0.8, (0.5, 0.866)),
    )

    assert ranks(source).search == 1


def test_a_target_beyond_the_limit_is_not_found_by_that_method() -> None:
    source = source_of(
        passage("p-other", Color.RED, True, 0.9, (0.9, 0.436)),
        passage("p-same", Color.GRAY, False, 0.95, (1.0, 0.0)),
        passage("p-target", Color.GRAY, True, 0.9, (0.6, 0.8)),
    )

    assert ranks(source, limit=2).text_only is None
    assert ranks(source, limit=3).text_only == 3


def test_a_passage_without_an_identity_never_counts_as_the_target() -> None:
    source = source_of(passage("p-lost", Color.GRAY, True, 0.9, (1.0, 0.0)))

    assert ranks(source) == MethodRanks(search=None, features_only=None, text_only=None)


def test_the_same_request_gives_the_same_ranks_every_time() -> None:
    source = source_of(
        passage("p-target", Color.GRAY, True, 0.9, (0.6, 0.8)),
        passage("p-same", Color.GRAY, False, 0.95, (1.0, 0.0)),
    )

    assert ranks(source) == ranks(source)
