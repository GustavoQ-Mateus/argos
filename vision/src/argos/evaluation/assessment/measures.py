from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final

from argos.evaluation.assessment.search_hits import MethodRanks
from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.characteristic_scores import Reading, score_feature
from argos.evaluation.domain.validation.passage_quality import (
    PassageMatch,
    PassageQuality,
    PassageTrace,
    match_passages,
    quality_of,
)
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth
from argos.evaluation.domain.validation.tracking_metrics import TrackingCounts
from argos.evaluation.validation.observation import ObservedPassage
from argos.evaluation.validation.readings import BODY_STYLE, CARGO, COLOR, TYPE, readings_of, van_types
from argos.vision import IndexedPassage, Passage
from argos.vision.domain.observation import Observation

READING_FEATURES: Final = (TYPE, BODY_STYLE, COLOR, CARGO)
METHODS: Final = ("search", "features_only", "text_only")
NIGHT: Final = "night"
DAY: Final = "day"
NOT_OBSERVED: Final = "not_observed"
TOP_POSITIONS: Final = 5


@dataclass(frozen=True, slots=True)
class FeatureRates:
    accuracy: float
    not_observed_rate: float
    observed: int
    total: int


@dataclass(frozen=True, slots=True)
class SearchCounts:
    first: int
    top_five: int
    scenarios: int


@dataclass(frozen=True, slots=True)
class ScenarioMeasurement:
    truth: ScenarioTruth
    passages: tuple[IndexedPassage, ...]
    ranks: Mapping[str, MethodRanks]


@dataclass(frozen=True, slots=True)
class Measures:
    scenarios: int
    counted_vehicles: int
    small_boxes: int
    detection_ap50: float
    hota: float
    identity_switches: int
    fragmentations: int
    passages_with_identity: int
    passages_without_identity: int
    bad_passage_rate: float
    features: Mapping[str, FeatureRates]
    groups: Mapping[str, Mapping[str, FeatureRates]]
    vans: Mapping[str, int]
    search: Mapping[str, Mapping[str, SearchCounts]]


def measure(scenarios: Sequence[ScenarioMeasurement], detection_ap50: float, tracking: TrackingCounts) -> Measures:
    matches = [_matches_of(scenario) for scenario in scenarios]
    readings = [
        reading for scenario, found in zip(scenarios, matches, strict=True) for reading in _readings(scenario, found)
    ]
    quality = _passage_quality(matches)
    return Measures(
        scenarios=len(scenarios),
        counted_vehicles=sum(
            len({identity for frame in item.truth.frames for identity in frame.counted}) for item in scenarios
        ),
        small_boxes=sum(len(frame.ignored) for item in scenarios for frame in item.truth.frames),
        detection_ap50=detection_ap50,
        hota=tracking.hota,
        identity_switches=tracking.identity_switches,
        fragmentations=tracking.fragmentations,
        passages_with_identity=quality.with_identity,
        passages_without_identity=quality.without_identity,
        bad_passage_rate=quality.bad_rate,
        features=_rates(readings, None),
        groups={group: _rates(readings, group) for group in _groups_of(readings)},
        vans=dict(_vans(scenarios, matches)),
        search=_search_counts(scenarios),
    )


def _passage_quality(matches: Sequence[Sequence[PassageMatch]]) -> PassageQuality:
    total = PassageQuality(0, 0, 0, 0, 0)
    for found in matches:
        total = total.plus(quality_of(found))
    return total


def _observed(entry: IndexedPassage) -> ObservedPassage:
    passage = entry.passage
    return ObservedPassage(_trace_of(passage), Observation(passage.features, entry.embeddings))


def _trace_of(passage: Passage) -> PassageTrace:
    return PassageTrace(
        passage.passage_id,
        {
            tracked.frame_index: Box(tracked.box.left, tracked.box.top, tracked.box.width, tracked.box.height)
            for tracked in passage.boxes
        },
    )


def _matches_of(scenario: ScenarioMeasurement) -> tuple[PassageMatch, ...]:
    traces = [_observed(entry).trace for entry in scenario.passages]
    return match_passages(traces, [frame.counted for frame in scenario.truth.frames])


def identities_of(truth: ScenarioTruth, passages: Sequence[IndexedPassage]) -> dict[str, str | None]:
    traces = [_trace_of(entry.passage) for entry in passages]
    matches = match_passages(traces, [frame.counted for frame in truth.frames])
    return {match.passage_id: match.identity for match in matches}


def _readings(scenario: ScenarioMeasurement, matches: Sequence[PassageMatch]) -> list[Reading]:
    observed = [_observed(entry) for entry in scenario.passages]
    found = readings_of(scenario.truth, matches, observed)
    if scenario.truth.weather == NIGHT:
        return found
    return [replace(reading, groups=(*reading.groups, DAY)) for reading in found]


def _rates(readings: Sequence[Reading], group: str | None) -> dict[str, FeatureRates]:
    rates: dict[str, FeatureRates] = {}
    for name in READING_FEATURES:
        score = score_feature(readings, name, group)
        accuracy = score.balanced_accuracy if name == CARGO else score.accuracy_when_observed
        observed = score.correct + score.wrong
        rates[name] = FeatureRates(accuracy, score.not_observed_rate, observed, observed + score.not_observed)
    return rates


def _groups_of(readings: Sequence[Reading]) -> list[str]:
    return sorted({group for reading in readings for group in reading.groups})


def _vans(scenarios: Sequence[ScenarioMeasurement], matches: Sequence[Sequence[PassageMatch]]) -> Counter[str]:
    counted: Counter[str] = Counter()
    for scenario, found in zip(scenarios, matches, strict=True):
        observed = [_observed(entry) for entry in scenario.passages]
        for value in van_types(scenario.truth, found, observed):
            counted[NOT_OBSERVED if value is None else str(value)] += 1
    return counted


def _search_counts(scenarios: Sequence[ScenarioMeasurement]) -> dict[str, dict[str, SearchCounts]]:
    languages = sorted({language for scenario in scenarios for language in scenario.ranks})
    counts: dict[str, dict[str, SearchCounts]] = {}
    for language in languages:
        ranked = [scenario.ranks[language] for scenario in scenarios if language in scenario.ranks]
        counts[language] = {method: _counts_of([getattr(item, method) for item in ranked]) for method in METHODS}
    return counts


def _counts_of(positions: Sequence[int | None]) -> SearchCounts:
    return SearchCounts(
        first=sum(position == 1 for position in positions),
        top_five=sum(position is not None and position <= TOP_POSITIONS for position in positions),
        scenarios=len(positions),
    )
