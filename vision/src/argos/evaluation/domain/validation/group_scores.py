from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from argos.evaluation.domain.validation.characteristic_scores import Reading, score_feature

ALL: Final = "all"
DAY: Final = "day"
NIGHT: Final = "night"


@dataclass(frozen=True, slots=True)
class GroupScore:
    count: int
    accuracy: float
    accuracy_when_observed: float
    not_observed_rate: float


def scores_by_group(readings: Sequence[Reading], balanced: Sequence[str]) -> dict[str, dict[str, GroupScore]]:
    features = sorted({reading.feature for reading in readings})
    groups = sorted({group for reading in readings for group in reading.groups})
    return {feature: _scores_of(readings, feature, groups, feature in balanced) for feature in features}


def truth_counts(readings: Sequence[Reading], feature: str) -> dict[str, tuple[int, int]]:
    return {str(truth): (correct, wrong) for truth, correct, wrong in score_feature(readings, feature).by_truth}


def _scores_of(
    readings: Sequence[Reading], feature: str, groups: Sequence[str], balanced: bool
) -> dict[str, GroupScore]:
    scores = {ALL: _score(readings, feature, balanced)}
    scores[DAY] = _score([reading for reading in readings if NIGHT not in reading.groups], feature, balanced)
    for group in groups:
        scores[group] = _score([reading for reading in readings if group in reading.groups], feature, balanced)
    return scores


def _score(readings: Sequence[Reading], feature: str, balanced: bool) -> GroupScore:
    score = score_feature(readings, feature)
    accuracy = score.balanced_accuracy if balanced else score.accuracy_when_observed
    count = score.correct + score.wrong + score.not_observed
    return GroupScore(count, accuracy, score.accuracy_when_observed, score.not_observed_rate)
