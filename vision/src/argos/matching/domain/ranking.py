from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from argos.matching.domain.comparison import Comparison, Outcome, compare
from argos.matching.domain.query import RequestedFeatures
from argos.vision import Passage


@dataclass(frozen=True, slots=True)
class Candidate:
    passage: Passage
    position: int
    confidence: float
    comparisons: tuple[Comparison, ...]
    similarity: float | None


def rank(
    requested: RequestedFeatures, passages: Sequence[Passage], similarities: Mapping[str, float] | None = None
) -> tuple[Candidate, ...]:
    by_passage = similarities or {}
    scored = [(passage, compare(requested, passage)) for passage in passages]
    ordered = sorted(scored, key=lambda item: order_of(item[0], item[1], by_passage.get(item[0].passage_id)))
    return tuple(
        Candidate(passage, position, confidence_of(comparisons), comparisons, by_passage.get(passage.passage_id))
        for position, (passage, comparisons) in enumerate(ordered, start=1)
    )


def order_of(
    passage: Passage, comparisons: tuple[Comparison, ...], similarity: float | None
) -> tuple[int, int, float, float, float, str]:
    matched = sum(1 for comparison in comparisons if comparison.outcome == Outcome.MATCHED)
    mismatched = sum(1 for comparison in comparisons if comparison.outcome == Outcome.MISMATCHED)
    tie_breaker = similarity if similarity is not None else float("-inf")
    return (
        mismatched - matched,
        -matched,
        -tie_breaker,
        -confidence_of(comparisons),
        passage.start_seconds,
        passage.passage_id,
    )


def confidence_of(comparisons: tuple[Comparison, ...]) -> float:
    if not comparisons:
        return 0.0
    confirmed = sum(comparison.confidence or 0.0 for comparison in comparisons if comparison.outcome == Outcome.MATCHED)
    return confirmed / len(comparisons)
