from collections.abc import Sequence
from dataclasses import dataclass, replace

from argos.evaluation.domain.validation.selection import ConfidencePoint

Value = str | bool


@dataclass(frozen=True, slots=True)
class Reading:
    feature: str
    truth: Value
    observed: Value | None
    groups: tuple[str, ...] = ()
    confidence: float | None = None

    @property
    def is_observed(self) -> bool:
        return self.observed is not None

    @property
    def is_correct(self) -> bool:
        return self.observed == self.truth


@dataclass(frozen=True, slots=True)
class FeatureScore:
    correct: int
    wrong: int
    not_observed: int
    by_truth: tuple[tuple[Value, int, int], ...]

    @property
    def accuracy_when_observed(self) -> float:
        observed = self.correct + self.wrong
        return self.correct / observed if observed else 0.0

    @property
    def balanced_accuracy(self) -> float:
        rates = [correct / (correct + wrong) for _, correct, wrong in self.by_truth if correct + wrong]
        return sum(rates) / len(rates) if rates else 0.0

    @property
    def not_observed_rate(self) -> float:
        total = self.correct + self.wrong + self.not_observed
        return self.not_observed / total if total else 0.0


def score_feature(readings: Sequence[Reading], feature: str, group: str | None = None) -> FeatureScore:
    chosen = [reading for reading in readings if reading.feature == feature and _in_group(reading, group)]
    observed = [reading for reading in chosen if reading.is_observed]
    truths = sorted({reading.truth for reading in observed}, key=str)
    return FeatureScore(
        correct=sum(reading.is_correct for reading in observed),
        wrong=sum(not reading.is_correct for reading in observed),
        not_observed=len(chosen) - len(observed),
        by_truth=tuple(
            (
                truth,
                sum(reading.is_correct for reading in observed if reading.truth == truth),
                sum(not reading.is_correct for reading in observed if reading.truth == truth),
            )
            for truth in truths
        ),
    )


def hit_share(readings: Sequence[Reading]) -> float:
    if not readings:
        return 0.0
    return sum(reading.is_correct for reading in readings) / len(readings)


def _in_group(reading: Reading, group: str | None) -> bool:
    return group is None or group in reading.groups


def thresholded(readings: Sequence[Reading], threshold: float) -> list[Reading]:
    return [
        replace(reading, observed=None)
        if reading.confidence is not None and reading.confidence < threshold
        else reading
        for reading in readings
    ]


def confidence_curve(
    readings: Sequence[Reading], feature: str, grid: Sequence[float], balanced: bool = False
) -> list[ConfidencePoint]:
    points: list[ConfidencePoint] = []
    for value in grid:
        score = score_feature(thresholded(readings, value), feature)
        accuracy = score.balanced_accuracy if balanced else score.accuracy_when_observed
        points.append(ConfidencePoint(value, accuracy, score.not_observed_rate))
    return points
