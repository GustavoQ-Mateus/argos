from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Self

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.overlap import overlap_matrix

MATCH_IOU = 0.5
MIXED_BELOW_PURITY = 0.8


@dataclass(frozen=True, slots=True)
class PassageTrace:
    passage_id: str
    boxes: Mapping[int, Box]


@dataclass(frozen=True, slots=True)
class PassageMatch:
    passage_id: str
    identity: str | None
    purity: float


@dataclass(frozen=True, slots=True)
class PassageQuality:
    with_identity: int
    without_identity: int
    mixed: int
    broken: int
    bad: int

    @property
    def bad_rate(self) -> float:
        return self.bad / self.with_identity if self.with_identity else 0.0

    def plus(self, other: Self) -> Self:
        return type(self)(
            with_identity=self.with_identity + other.with_identity,
            without_identity=self.without_identity + other.without_identity,
            mixed=self.mixed + other.mixed,
            broken=self.broken + other.broken,
            bad=self.bad + other.bad,
        )


def match_passages(
    passages: Sequence[PassageTrace], truths_by_frame: Sequence[Mapping[str, Box]]
) -> tuple[PassageMatch, ...]:
    return tuple(_match(passage, truths_by_frame) for passage in passages)


def judge_passages(passages: Sequence[PassageTrace], truths_by_frame: Sequence[Mapping[str, Box]]) -> PassageQuality:
    return quality_of(match_passages(passages, truths_by_frame))


def quality_of(matches: Sequence[PassageMatch]) -> PassageQuality:
    identified = [match for match in matches if match.identity is not None]
    passages_per_identity = Counter(match.identity for match in identified)
    mixed = [match for match in identified if match.purity < MIXED_BELOW_PURITY]
    broken = [match for match in identified if passages_per_identity[match.identity] > 1]
    bad = {match.passage_id for match in mixed} | {match.passage_id for match in broken}
    return PassageQuality(
        with_identity=len(identified),
        without_identity=len(matches) - len(identified),
        mixed=len(mixed),
        broken=len(broken),
        bad=len(bad),
    )


def _match(passage: PassageTrace, truths_by_frame: Sequence[Mapping[str, Box]]) -> PassageMatch:
    votes = Counter(
        identity
        for frame, box in passage.boxes.items()
        if frame < len(truths_by_frame) and (identity := _best_identity(box, truths_by_frame[frame])) is not None
    )
    if not votes:
        return PassageMatch(passage.passage_id, None, 0.0)
    identity, count = min(votes.items(), key=lambda vote: (-vote[1], vote[0]))
    return PassageMatch(passage.passage_id, identity, count / votes.total())


def _best_identity(box: Box, truths: Mapping[str, Box]) -> str | None:
    if not truths:
        return None
    identities = list(truths)
    overlaps = overlap_matrix([box], [truths[identity] for identity in identities])[0]
    best = int(overlaps.argmax())
    return identities[best] if overlaps[best] >= MATCH_IOU else None
