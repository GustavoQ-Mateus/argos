from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Final, Protocol, cast

from argos.evaluation.assessment.measures import Measures, ScenarioMeasurement, identities_of, measure
from argos.evaluation.assessment.phrases import LANGUAGES, search_phrase, target_of
from argos.evaluation.assessment.search_hits import MethodRanks, rank_target
from argos.evaluation.assessment.search_timing import SEARCHES_TIMED, SearchTiming, time_searches
from argos.evaluation.assessment.targets import Performance
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth
from argos.evaluation.domain.validation.tracking_metrics import TrackingCounts
from argos.evaluation.validation.recording import Recording
from argos.evaluation.validation.runner import BYTES_PER_GIGABYTE, Probes
from argos.evaluation.validation.stages import detection_precision, summed_tracking
from argos.evaluation.validation.tracking import track_recording
from argos.matching.domain.ports import PassageSource, TextEncoder
from argos.matching.domain.search import Aggregation, SearchParameters, search
from argos.vision import IndexedVideo, ModelVersion
from argos.vision.domain.ports import Tracker
from argos.vision.domain.records import ProcessResult

ORDER_KEY: Final = "{scenario}/{language}"
MEASURE_DIFFERENCE: Final = "measure {path}"
ORDER_DIFFERENCE: Final = "candidate order of {key}"


class Pipeline(Protocol):
    def warm_up(self, name: str) -> None: ...

    def process(self, name: str) -> ProcessResult: ...

    def record(self, name: str) -> Recording: ...

    def new_tracker(self, frames_per_second: float) -> Tracker: ...


@dataclass(frozen=True, slots=True)
class OpenedSearch:
    sources: tuple[PassageSource, ...]
    encoder: TextEncoder


@dataclass(frozen=True, slots=True)
class Ports:
    pipeline: Pipeline
    store: Callable[[Sequence[IndexedVideo]], None]
    open_search: Callable[[], OpenedSearch]
    probes: Probes


@dataclass(frozen=True, slots=True)
class SearchSettings:
    aggregation: Aggregation
    limit: int
    detection_threshold: float


@dataclass(frozen=True, slots=True)
class Execution:
    measurements: tuple[ScenarioMeasurement, ...]
    measures: Measures
    orders: Mapping[str, tuple[str, ...]]
    detection_ap50: float
    tracking: TrackingCounts
    performance: Performance
    opening_seconds: float
    timing: SearchTiming
    models: tuple[ModelVersion, ...]


@dataclass(frozen=True, slots=True)
class Comparison:
    identical: bool
    differences: tuple[str, ...]


def run_execution(
    names: Sequence[str], truths: Mapping[str, ScenarioTruth], ports: Ports, settings: SearchSettings
) -> Execution:
    ordered = [truths[name] for name in names]
    results, frames_per_second, peak_gigabytes = _timed_flow(names, ports)
    videos = [result.indexed for result in results]
    ap50, tracking = _detection_and_tracking(names, ordered, ports.pipeline, settings.detection_threshold)
    ports.store(videos)
    started = ports.probes.clock()
    opened = ports.open_search()
    opening_seconds = ports.probes.clock() - started
    measurements, orders = _searches(ordered, opened, settings)
    timing = _timed_searches(measurements, opened, settings, ports.probes.clock)
    return Execution(
        measurements=tuple(measurements),
        measures=measure(measurements, ap50, tracking),
        orders=orders,
        detection_ap50=ap50,
        tracking=tracking,
        performance=Performance(frames_per_second, peak_gigabytes, timing.p95),
        opening_seconds=opening_seconds,
        timing=timing,
        models=_models_with_weights(videos, opened.encoder),
    )


def compare(first: Execution, second: Execution) -> Comparison:
    first_measures = _flatten(asdict(first.measures))
    second_measures = _flatten(asdict(second.measures))
    differences = [
        MEASURE_DIFFERENCE.format(path=path)
        for path in sorted(set(first_measures) | set(second_measures))
        if first_measures.get(path) != second_measures.get(path)
    ]
    differences += [
        ORDER_DIFFERENCE.format(key=key)
        for key in sorted(set(first.orders) | set(second.orders))
        if first.orders.get(key) != second.orders.get(key)
    ]
    return Comparison(not differences, tuple(differences))


def _timed_flow(names: Sequence[str], ports: Ports) -> tuple[list[ProcessResult], float, float]:
    probes = ports.probes
    probes.release()
    ports.pipeline.warm_up(names[0])
    probes.reset_memory()
    started = probes.clock()
    results = [ports.pipeline.process(name) for name in names]
    seconds = probes.clock() - started
    peak = probes.peak_memory_bytes() or 0
    frames = sum(result.frames for result in results)
    return results, frames / seconds, peak / BYTES_PER_GIGABYTE


def _detection_and_tracking(
    names: Sequence[str], truths: Sequence[ScenarioTruth], pipeline: Pipeline, threshold: float
) -> tuple[float, TrackingCounts]:
    recordings = [pipeline.record(name) for name in names]
    tracked = [
        track_recording(recording, pipeline.new_tracker(truth.frames_per_second), threshold)
        for truth, recording in zip(truths, recordings, strict=True)
    ]
    return detection_precision(truths, recordings), summed_tracking(truths, tracked)


def _searches(
    truths: Sequence[ScenarioTruth], opened: OpenedSearch, settings: SearchSettings
) -> tuple[list[ScenarioMeasurement], dict[str, tuple[str, ...]]]:
    measurements: list[ScenarioMeasurement] = []
    orders: dict[str, tuple[str, ...]] = {}
    for truth, source in zip(truths, opened.sources, strict=True):
        passages = source.load()[0].passages
        identities = identities_of(truth, passages)
        target = target_of(truth)
        ranks: dict[str, MethodRanks] = {}
        for language in LANGUAGES:
            text = search_phrase(target, language)
            ranks[language] = rank_target(
                text, [source], opened.encoder, settings.aggregation, settings.limit, identities, target.identity
            )
            outcome = search(text, [source], opened.encoder, SearchParameters(settings.aggregation, settings.limit))
            key = ORDER_KEY.format(scenario=truth.name, language=language)
            orders[key] = tuple(candidate.passage.passage_id for candidate in outcome.candidates)
        measurements.append(ScenarioMeasurement(truth, tuple(passages), ranks))
    return measurements, orders


def _timed_searches(
    measurements: Sequence[ScenarioMeasurement],
    opened: OpenedSearch,
    settings: SearchSettings,
    clock: Callable[[], float],
) -> SearchTiming:
    phrases = [
        search_phrase(target_of(measurement.truth), language) for measurement in measurements for language in LANGUAGES
    ]
    parameters = SearchParameters(settings.aggregation, settings.limit)
    return time_searches(
        lambda text: search(text, opened.sources, opened.encoder, parameters), phrases, SEARCHES_TIMED, clock
    )


def _models_with_weights(videos: Sequence[IndexedVideo], encoder: TextEncoder) -> tuple[ModelVersion, ...]:
    models: dict[tuple[str, str, str], ModelVersion] = {}
    for model in (*videos[0].models, encoder.version):
        if model.sha256 is not None:
            models.setdefault((model.name, model.version, model.sha256), model)
    return tuple(models.values())


def _flatten(values: Mapping[str, Any], prefix: str = "") -> dict[str, Any]:
    flat: dict[str, Any] = {}
    for key, value in values.items():
        path = f"{prefix}{key}"
        if isinstance(value, Mapping):
            flat.update(_flatten(cast(Mapping[str, Any], value), f"{path}."))
        else:
            flat[path] = value
    return flat
