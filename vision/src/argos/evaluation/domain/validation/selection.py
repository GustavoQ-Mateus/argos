from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

TIE_MARGIN = 0.01
MAXIMUM_PRECISION_LOSS = 0.005
TARGET_ACCURACY = 0.85
MAXIMUM_NOT_OBSERVED = 0.2
CONFIDENCE_GRID = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
FLOAT_TOLERANCE = 1e-9


class NoEligibleCandidateError(Exception):
    def __init__(self) -> None:
        super().__init__("no candidate is eligible under the pre-registered rules")


@dataclass(frozen=True, slots=True)
class DetectorResult:
    size: str
    precision: str
    average_precision: float
    hota: float
    frames_per_second: float
    peak_memory_gigabytes: float


@dataclass(frozen=True, slots=True)
class PrecisionResult:
    precision: str
    average_precision: float
    accuracies: Mapping[str, float] = field(default_factory=dict[str, float])


@dataclass(frozen=True, slots=True)
class TrackerResult:
    name: str
    hota: float
    bad_rate: float
    identity_switches: int


@dataclass(frozen=True, slots=True)
class FormationResult:
    close_delay_seconds: float
    min_frames: int
    bad_rate: float
    with_identity: int


@dataclass(frozen=True, slots=True)
class CropResult:
    border_margin_pixels: int
    min_crop_width_pixels: int
    min_crop_interval_seconds: float
    hit_share: float


@dataclass(frozen=True, slots=True)
class PhraseResult:
    candidate: int
    accuracy: float


@dataclass(frozen=True, slots=True)
class ConfidencePoint:
    value: float
    accuracy_when_observed: float
    not_observed_rate: float


@dataclass(frozen=True, slots=True)
class ConfidenceChoice:
    value: float
    target_reached: bool
    not_observed_within_target: bool


def choose_detector(
    candidates: Sequence[DetectorResult], minimum_frames_per_second: float, maximum_memory_gigabytes: float
) -> DetectorResult:
    eligible = [
        candidate
        for candidate in candidates
        if candidate.frames_per_second >= minimum_frames_per_second
        and candidate.peak_memory_gigabytes <= maximum_memory_gigabytes
    ]
    if not eligible:
        raise NoEligibleCandidateError
    precise = _within_margin(eligible, lambda candidate: candidate.average_precision)
    tracked = _within_margin(precise, lambda candidate: candidate.hota)
    return min(tracked, key=lambda candidate: (-candidate.frames_per_second, candidate.peak_memory_gigabytes))


def choose_precision(reference: PrecisionResult, candidate: PrecisionResult) -> str:
    loss = reference.average_precision - candidate.average_precision
    if loss > MAXIMUM_PRECISION_LOSS + FLOAT_TOLERANCE:
        return reference.precision
    if any(candidate.accuracies.get(feature, -1.0) < value for feature, value in reference.accuracies.items()):
        return reference.precision
    return candidate.precision


def choose_tracker(results: Sequence[TrackerResult]) -> TrackerResult:
    if not results:
        raise NoEligibleCandidateError
    contenders = _within_margin(results, lambda result: result.hota)
    return min(contenders, key=lambda result: (result.bad_rate, result.identity_switches, result.name))


def choose_formation(results: Sequence[FormationResult]) -> FormationResult:
    if not results:
        raise NoEligibleCandidateError
    return min(
        results,
        key=lambda result: (result.bad_rate, -result.with_identity, result.close_delay_seconds, result.min_frames),
    )


def choose_crops(results: Sequence[CropResult]) -> CropResult:
    if not results:
        raise NoEligibleCandidateError
    contenders = _within_margin(results, lambda result: result.hit_share)
    return max(
        contenders,
        key=lambda result: (
            result.border_margin_pixels,
            result.min_crop_width_pixels,
            result.min_crop_interval_seconds,
        ),
    )


def choose_phrases(results: Sequence[PhraseResult]) -> PhraseResult:
    if not results:
        raise NoEligibleCandidateError
    best = max(result.accuracy for result in results)
    leaders = [result for result in results if result.accuracy >= best - FLOAT_TOLERANCE]
    return min(leaders, key=lambda result: result.candidate)


def choose_confidence(curve: Sequence[ConfidencePoint]) -> ConfidenceChoice:
    if not curve:
        raise NoEligibleCandidateError
    ordered = sorted(curve, key=lambda point: point.value)
    allowed = [point for point in ordered if point.not_observed_rate <= MAXIMUM_NOT_OBSERVED + FLOAT_TOLERANCE]
    accurate = [point for point in allowed if point.accuracy_when_observed >= TARGET_ACCURACY - FLOAT_TOLERANCE]
    if accurate:
        return ConfidenceChoice(accurate[0].value, target_reached=True, not_observed_within_target=True)
    if allowed:
        best = max(allowed, key=lambda point: (point.accuracy_when_observed, -point.value))
        return ConfidenceChoice(best.value, target_reached=False, not_observed_within_target=True)
    return ConfidenceChoice(ordered[0].value, target_reached=False, not_observed_within_target=False)


def _within_margin[Item](items: Sequence[Item], score: Callable[[Item], float]) -> list[Item]:
    best = max(score(item) for item in items)
    return [item for item in items if score(item) >= best - TIE_MARGIN - FLOAT_TOLERANCE]
