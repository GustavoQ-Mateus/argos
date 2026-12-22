from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.characteristic_scores import Reading, hit_share, score_feature
from argos.evaluation.domain.validation.detection_metrics import DetectionFrame, ScoredBox, average_precision
from argos.evaluation.domain.validation.passage_quality import PassageQuality, judge_passages, match_passages
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth
from argos.evaluation.domain.validation.selection import CropResult, FormationResult, PhraseResult
from argos.evaluation.domain.validation.tracking_metrics import TrackingCounts, score_tracking
from argos.evaluation.validation.observation import EmbeddingObserver, ObservedPassage, observe_variants
from argos.evaluation.validation.plan import ValidationPlan
from argos.evaluation.validation.readings import BODY_STYLE, CARGO, COLOR, FEATURES, TYPE, readings_of
from argos.evaluation.validation.recording import Recording
from argos.evaluation.validation.tracking import (
    TrackedFrames,
    form_tracks,
    passage_traces,
    to_box,
    tracking_frames,
)
from argos.vision.domain.features import Feature
from argos.vision.domain.limits import Limits
from argos.vision.domain.ports import CropReadings, FeatureObserver
from argos.vision.domain.video import Frame

CropKey = tuple[int, int, float]
FramesOf = Callable[[ScenarioTruth], Iterable[Frame]]
Phrases = Mapping[Feature, tuple[str, ...]]
NO_CONFIDENCE = 0.0
UNUSED_PIXELS = 1
READING_FEATURES = (TYPE, BODY_STYLE, COLOR, CARGO)


class PhraseObserver(EmbeddingObserver, Protocol):
    def with_phrases(self, phrases: Phrases) -> "PhraseObserver": ...

    def observe(self, crops: Sequence[Frame]) -> CropReadings: ...


@dataclass(frozen=True, slots=True)
class CropVariant:
    point: CropKey
    limits: Limits


def detection_precision(truths: Sequence[ScenarioTruth], recordings: Sequence[Recording]) -> float:
    frames = [
        DetectionFrame(
            truths=tuple(frame.counted.values()),
            ignored=frame.ignored,
            detections=tuple(ScoredBox(to_box(found.box), found.confidence) for found in detections),
        )
        for truth, recording in zip(truths, recordings, strict=True)
        for frame, detections in zip(truth.frames, recording.frames, strict=True)
    ]
    return average_precision(frames)


def summed_tracking(truths: Sequence[ScenarioTruth], tracked: Sequence[TrackedFrames]) -> TrackingCounts:
    parts = [score_tracking(tracking_frames(truth, frames)) for truth, frames in zip(truths, tracked, strict=True)]
    total = parts[0]
    for part in parts[1:]:
        total = total.plus(part)
    return total


def formation_limits(close_delay_seconds: float, minimum_frames: int) -> Limits:
    return Limits(
        close_delay_seconds,
        minimum_frames,
        0,
        UNUSED_PIXELS,
        0.0,
        NO_CONFIDENCE,
        NO_CONFIDENCE,
        NO_CONFIDENCE,
        NO_CONFIDENCE,
    )


def formation_results(
    truths: Sequence[ScenarioTruth], tracked: Sequence[TrackedFrames], plan: ValidationPlan
) -> list[FormationResult]:
    return [
        _formation_result(truths, tracked, delay, minimum)
        for delay in plan.close_delays
        for minimum in plan.minimum_frames
    ]


def _formation_result(
    truths: Sequence[ScenarioTruth], tracked: Sequence[TrackedFrames], delay: float, minimum: int
) -> FormationResult:
    limits = formation_limits(delay, minimum)
    total = PassageQuality(0, 0, 0, 0, 0)
    for truth, frames in zip(truths, tracked, strict=True):
        tracks = form_tracks(frames, limits, truth.frames_per_second)
        total = total.plus(judge_passages(passage_traces(tracks, truth.name), _counted(truth)))
    return FormationResult(delay, minimum, total.bad_rate, total.with_identity)


def crop_variants(plan: ValidationPlan, formation: FormationResult) -> list[CropVariant]:
    return [
        CropVariant(
            (margin, width, interval),
            Limits(
                formation.close_delay_seconds,
                formation.min_frames,
                margin,
                width,
                interval,
                NO_CONFIDENCE,
                NO_CONFIDENCE,
                NO_CONFIDENCE,
                NO_CONFIDENCE,
            ),
        )
        for margin in plan.border_margins
        for width in plan.crop_widths
        for interval in plan.crop_intervals
    ]


def observe_scenarios[Key](
    truths: Sequence[ScenarioTruth],
    tracked: Sequence[TrackedFrames],
    frames_of: FramesOf,
    variants: Mapping[Key, Limits],
    observer: FeatureObserver,
) -> dict[Key, list[list[ObservedPassage]]]:
    observed: dict[Key, list[list[ObservedPassage]]] = {key: [] for key in variants}
    for truth, frames in zip(truths, tracked, strict=True):
        per_variant = observe_variants(
            frames_of(truth), frames, variants, observer, truth.frames_per_second, truth.name
        )
        for key, passages in per_variant.items():
            observed[key].append(passages)
    return observed


def readings_by_scenario(
    truths: Sequence[ScenarioTruth], observed: Sequence[Sequence[ObservedPassage]]
) -> list[Reading]:
    readings: list[Reading] = []
    for truth, passages in zip(truths, observed, strict=True):
        matches = match_passages([passage.trace for passage in passages], _counted(truth))
        readings += readings_of(truth, matches, passages)
    return readings


def crop_results(
    truths: Sequence[ScenarioTruth], observed: Mapping[CropKey, Sequence[Sequence[ObservedPassage]]]
) -> list[CropResult]:
    return [
        CropResult(margin, width, interval, hit_share(readings_by_scenario(truths, per_scenario)))
        for (margin, width, interval), per_scenario in observed.items()
    ]


def phrase_results(
    truths: Sequence[ScenarioTruth],
    tracked: Sequence[TrackedFrames],
    frames_of: FramesOf,
    limits: Limits,
    base: PhraseObserver,
    wrap: Callable[[PhraseObserver], FeatureObserver],
    plan: ValidationPlan,
) -> dict[Feature, list[PhraseResult]]:
    results: dict[Feature, list[PhraseResult]] = {}
    for feature in (Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO):
        results[feature] = [
            _phrase_result(truths, tracked, frames_of, limits, base, wrap, plan, feature, candidate)
            for candidate in range(plan.phrases.count(feature))
        ]
    return results


def current_phrases(plan: ValidationPlan) -> dict[Feature, tuple[str, ...]]:
    return {feature: plan.phrases.phrases(feature, 0) for feature in (Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO)}


def phrases_with(plan: ValidationPlan, choices: Mapping[Feature, int]) -> dict[Feature, tuple[str, ...]]:
    return {feature: plan.phrases.phrases(feature, choices.get(feature, 0)) for feature in current_phrases(plan)}


def _phrase_result(
    truths: Sequence[ScenarioTruth],
    tracked: Sequence[TrackedFrames],
    frames_of: FramesOf,
    limits: Limits,
    base: PhraseObserver,
    wrap: Callable[[PhraseObserver], FeatureObserver],
    plan: ValidationPlan,
    feature: Feature,
    candidate: int,
) -> PhraseResult:
    observer = wrap(base.with_phrases(phrases_with(plan, {feature: candidate})))
    observed = observe_scenarios(truths, tracked, frames_of, {0: limits}, observer)[0]
    accuracies = accuracies_of(readings_by_scenario(truths, observed))
    return PhraseResult(candidate, accuracies[FEATURES_NAME[feature]])


def accuracies_of(readings: Sequence[Reading]) -> dict[str, float]:
    scores = {name: score_feature(readings, name) for name in READING_FEATURES}
    return {
        name: score.balanced_accuracy if name == CARGO else score.accuracy_when_observed
        for name, score in scores.items()
    }


def _counted(truth: ScenarioTruth) -> list[Mapping[str, Box]]:
    return [frame.counted for frame in truth.frames]


FEATURES_NAME = {feature: name for name, feature in FEATURES.items()}
