from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from argos.matching.domain.ports import PassageSource, TextEncoder
from argos.matching.domain.query import parse_query
from argos.matching.domain.ranking import rank
from argos.matching.domain.search import Aggregation, SearchParameters, search, similarities_of
from argos.vision import Passage

NO_SIMILARITY = float("-inf")


@dataclass(frozen=True, slots=True)
class MethodRanks:
    search: int | None
    features_only: int | None
    text_only: int | None


def rank_target(
    text: str,
    sources: Sequence[PassageSource],
    encoder: TextEncoder,
    aggregation: Aggregation,
    limit: int,
    identity_of: Mapping[str, str | None],
    target_identity: str,
) -> MethodRanks:
    outcome = search(text, sources, encoder, SearchParameters(aggregation, limit))
    entries = tuple(entry for source in sources for video in source.load() for entry in video.passages)
    passages = [entry.passage for entry in entries]
    parsed = parse_query(text)
    similarities = similarities_of(parsed, entries, encoder, aggregation)
    features_only = rank(replace(parsed.requested, roof_cargo=None), passages)
    return MethodRanks(
        search=_position_of(
            target_identity, [candidate.passage.passage_id for candidate in outcome.candidates], identity_of
        ),
        features_only=_position_of(
            target_identity, [item.passage.passage_id for item in features_only[:limit]], identity_of
        ),
        text_only=_position_of(target_identity, _by_similarity(passages, similarities)[:limit], identity_of),
    )


def _by_similarity(passages: Sequence[Passage], similarities: Mapping[str, float]) -> list[str]:
    ordered = sorted(
        passages, key=lambda passage: (-similarities.get(passage.passage_id, NO_SIMILARITY), passage.passage_id)
    )
    return [passage.passage_id for passage in ordered]


def _position_of(target_identity: str, passage_ids: Sequence[str], identity_of: Mapping[str, str | None]) -> int | None:
    for position, passage_id in enumerate(passage_ids, start=1):
        if identity_of.get(passage_id) == target_identity:
            return position
    return None
