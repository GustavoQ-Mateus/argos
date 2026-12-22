import itertools
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from argos.evaluation.domain.validation.characteristic_scores import Reading, confidence_curve, thresholded
from argos.evaluation.domain.validation.group_scores import GroupScore, scores_by_group, truth_counts
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth, check_alignment
from argos.evaluation.domain.validation.selection import (
    ConfidenceChoice,
    ConfidencePoint,
    CropResult,
    DetectorResult,
    FormationResult,
    PrecisionResult,
    TrackerResult,
    choose_confidence,
    choose_crops,
    choose_detector,
    choose_formation,
    choose_phrases,
    choose_precision,
    choose_tracker,
)
from argos.evaluation.validation.observation import CachedObserver
from argos.evaluation.validation.plan import ValidationPlan
from argos.evaluation.validation.readings import BODY_STYLE, CARGO, COLOR, TYPE
from argos.evaluation.validation.recording import Recording, load_recording, record, save_recording
from argos.evaluation.validation.stages import (
    PhraseObserver,
    accuracies_of,
    crop_results,
    crop_variants,
    detection_precision,
    formation_results,
    observe_scenarios,
    phrase_results,
    phrases_with,
    readings_by_scenario,
    summed_tracking,
)
from argos.evaluation.validation.tracking import TrackedFrames, track_recording
from argos.vision.domain.features import Feature
from argos.vision.domain.limits import Limits
from argos.vision.domain.ports import Detector, FeatureObserver, FrameSource, Tracker
from argos.vision.domain.process import FRAME_BATCH_SIZE, process_video
from argos.vision.domain.video import Frame

BYTES_PER_GIGABYTE = 1024**3
REFERENCE_PRECISION = "fp32"
CANDIDATE_PRECISION = "fp16"
FINAL_REPEATS = 3
CONFIDENCE_FEATURES = (TYPE, BODY_STYLE, COLOR, CARGO)
Record = Callable[[str, Mapping[str, str | int | float], Mapping[str, float]], None]


@dataclass(frozen=True, slots=True)
class Probes:
    clock: Callable[[], float]
    reset_memory: Callable[[], None]
    peak_memory_bytes: Callable[[], int | None]
    release: Callable[[], None]


@dataclass(frozen=True, slots=True)
class Ports:
    source_of: Callable[[ScenarioTruth], FrameSource]
    detector: Callable[[str, str, float], Detector]
    tracker: Callable[[str, float], Tracker]
    observer: Callable[[str], PhraseObserver]
    record: Record
    probes: Probes


@dataclass(frozen=True, slots=True)
class FinalRun:
    frames_per_second: float
    peak_memory_gigabytes: float
    passages: int


@dataclass(frozen=True, slots=True)
class FinalMeasurement:
    runs: tuple[FinalRun, ...]
    passages_in_selection: int


@dataclass(frozen=True, slots=True)
class Outcome:
    detector: DetectorResult
    detectors: tuple[DetectorResult, ...]
    detector_reverted_to_reference: bool
    tracker: TrackerResult
    trackers: tuple[TrackerResult, ...]
    formations: tuple[FormationResult, ...]
    formation: FormationResult
    crops: tuple[CropResult, ...]
    crop: CropResult
    phrase_choices: Mapping[Feature, int]
    phrase_accuracies: Mapping[Feature, tuple[float, ...]]
    siglip_precision: str
    siglip_precisions: Mapping[str, Mapping[str, float]]
    confidence_choices: Mapping[str, ConfidenceChoice]
    confidence_curves: Mapping[str, tuple[ConfidencePoint, ...]]
    limits: Limits
    final: FinalMeasurement
    breakdown: Mapping[str, Mapping[str, GroupScore]]
    breakdown_without_confidence: Mapping[str, Mapping[str, GroupScore]]
    by_truth: Mapping[str, Mapping[str, tuple[int, int]]]


def run_validation(
    truths: Sequence[ScenarioTruth],
    video_hashes: Mapping[str, str],
    plan: ValidationPlan,
    ports: Ports,
    cache_dir: Path,
    fixed_detector: DetectorResult | None = None,
) -> Outcome:
    session = _Session(truths, video_hashes, plan, ports, cache_dir)
    return session.run(fixed_detector)


class _Session:
    def __init__(
        self,
        truths: Sequence[ScenarioTruth],
        video_hashes: Mapping[str, str],
        plan: ValidationPlan,
        ports: Ports,
        cache_dir: Path,
    ) -> None:
        self._truths = truths
        self._video_hashes = video_hashes
        self._plan = plan
        self._ports = ports
        self._cache_dir = cache_dir
        self._recordings: dict[tuple[str, str], list[Recording]] = {}
        self._tracked: dict[tuple[str, str, str], list[TrackedFrames]] = {}

    def run(self, fixed_detector: DetectorResult | None) -> Outcome:
        if fixed_detector is None:
            detectors, references = self._detector_stage()
            detector = choose_detector(
                detectors, self._plan.minimum_frames_per_second, self._plan.maximum_memory_gigabytes
            )
        else:
            detectors, references, detector = [fixed_detector], {}, fixed_detector
        trackers, formations_by_tracker = self._tracker_stage(detector)
        tracker = choose_tracker(trackers)
        formations = formations_by_tracker[tracker.name]
        formation = choose_formation(formations)
        tracked = self._tracked_of(detector.size, detector.precision, tracker.name)
        raw = self._ports.observer(REFERENCE_PRECISION)
        cache = CachedObserver(raw)
        crops = self._crop_stage(formation, tracked, cache)
        crop = choose_crops(crops)
        limits = self._limits_with(formation, crop)
        choices, accuracies = self._phrase_stage(limits, tracked, raw, cache)
        phrases = phrases_with(self._plan, choices)
        phrased = cache.using(raw.with_phrases(phrases))
        precisions, siglip_precision = self._siglip_precision_stage(limits, tracked, phrased, phrases, detector)
        reverted = fixed_detector is None and self._detector_characteristics(
            detector, tracker.name, limits, phrased, references
        )
        if reverted:
            detector = references[detector.size]
            tracked = self._tracked_of(detector.size, detector.precision, tracker.name)
        observer = self._observer_with(siglip_precision, phrases, phrased)
        curves, confidence_choices, readings = self._confidence_stage(limits, tracked, observer)
        final_limits = self._final_limits(limits, confidence_choices)
        measurement = self._final_stage(
            detector, tracker.name, siglip_precision, phrases, final_limits, tracked, observer
        )
        return Outcome(
            detector,
            tuple(detectors),
            reverted,
            tracker,
            tuple(trackers),
            tuple(formations),
            formation,
            tuple(crops),
            crop,
            choices,
            accuracies,
            siglip_precision,
            precisions,
            confidence_choices,
            curves,
            final_limits,
            measurement,
            self._breakdown(thresholded_by_feature(readings, final_limits)),
            self._breakdown(readings),
            {name: truth_counts(readings, name) for name in CONFIDENCE_FEATURES},
        )

    def _detector_stage(self) -> tuple[list[DetectorResult], dict[str, DetectorResult]]:
        chosen: list[DetectorResult] = []
        reference_results: dict[str, DetectorResult] = {}
        for size in self._plan.sizes:
            results = {precision: self._detector_result(size, precision) for precision in self._plan.precisions}
            reference = results[REFERENCE_PRECISION]
            candidate = results[CANDIDATE_PRECISION]
            precision = choose_precision(
                PrecisionResult(REFERENCE_PRECISION, reference.average_precision),
                PrecisionResult(CANDIDATE_PRECISION, candidate.average_precision),
            )
            chosen.append(results[precision])
            reference_results[size] = reference
        return chosen, reference_results

    def _detector_result(self, size: str, precision: str) -> DetectorResult:
        recordings = self._recordings_of(size, precision)
        average_precision = detection_precision(self._truths, recordings)
        hota = max(
            summed_tracking(self._truths, self._tracked_of(size, precision, name)).hota for name in self._plan.trackers
        )
        speed, memory = self._measure_speed(size, precision)
        result = DetectorResult(size, precision, average_precision, hota, speed, memory)
        self._ports.record(
            "detector",
            {"size": size, "precision": precision},
            {
                "average_precision_50": average_precision,
                "hota": hota,
                "frames_per_second": speed,
                "peak_memory_gigabytes": memory,
            },
        )
        return result

    def _tracker_stage(self, detector: DetectorResult) -> tuple[list[TrackerResult], dict[str, list[FormationResult]]]:
        results: list[TrackerResult] = []
        formations: dict[str, list[FormationResult]] = {}
        for name in self._plan.trackers:
            tracked = self._tracked_of(detector.size, detector.precision, name)
            counts = summed_tracking(self._truths, tracked)
            formations[name] = formation_results(self._truths, tracked, self._plan)
            best = choose_formation(formations[name])
            results.append(TrackerResult(name, counts.hota, best.bad_rate, counts.identity_switches))
            self._ports.record(
                "tracker",
                {"tracker": name, "size": detector.size, "precision": detector.precision},
                {
                    "hota": counts.hota,
                    "detection_accuracy": counts.detection_accuracy,
                    "association_accuracy": counts.association_accuracy,
                    "identity_switches": float(counts.identity_switches),
                    "fragmentations": float(counts.fragmentations),
                    "bad_passage_rate_best_formation": best.bad_rate,
                },
            )
        return results, formations

    def _crop_stage(
        self, formation: FormationResult, tracked: list[TrackedFrames], observer: FeatureObserver
    ) -> list[CropResult]:
        variants = crop_variants(self._plan, formation)
        observed = observe_scenarios(
            self._truths, tracked, self._frames_of, {variant.point: variant.limits for variant in variants}, observer
        )
        results = crop_results(self._truths, observed)
        for result in results:
            self._ports.record(
                "crops",
                {
                    "border_margin_pixels": result.border_margin_pixels,
                    "min_crop_width_pixels": result.min_crop_width_pixels,
                    "min_crop_interval_seconds": result.min_crop_interval_seconds,
                },
                {"hit_share": result.hit_share},
            )
        return results

    def _phrase_stage(
        self, limits: Limits, tracked: list[TrackedFrames], raw: PhraseObserver, cache: CachedObserver
    ) -> tuple[dict[Feature, int], dict[Feature, tuple[float, ...]]]:
        results = phrase_results(self._truths, tracked, self._frames_of, limits, raw, cache.using, self._plan)
        choices: dict[Feature, int] = {}
        accuracies: dict[Feature, tuple[float, ...]] = {}
        for feature, candidates in results.items():
            choices[feature] = choose_phrases(candidates).candidate
            accuracies[feature] = tuple(result.accuracy for result in candidates)
            for result in candidates:
                self._ports.record(
                    "phrases",
                    {"feature": feature.value, "candidate": result.candidate},
                    {"accuracy": result.accuracy},
                )
        return choices, accuracies

    def _siglip_precision_stage(
        self,
        limits: Limits,
        tracked: list[TrackedFrames],
        reference_observer: CachedObserver,
        phrases: Mapping[Feature, tuple[str, ...]],
        detector: DetectorResult,
    ) -> tuple[dict[str, dict[str, float]], str]:
        accuracies = {REFERENCE_PRECISION: self._accuracies(limits, tracked, reference_observer)}
        candidate_raw = self._ports.observer(CANDIDATE_PRECISION).with_phrases(phrases)
        accuracies[CANDIDATE_PRECISION] = self._accuracies(limits, tracked, CachedObserver(candidate_raw))
        for precision, values in accuracies.items():
            self._ports.record("siglip_precision", {"precision": precision}, values)
        precision = choose_precision(
            PrecisionResult(REFERENCE_PRECISION, detector.average_precision, accuracies[REFERENCE_PRECISION]),
            PrecisionResult(CANDIDATE_PRECISION, detector.average_precision, accuracies[CANDIDATE_PRECISION]),
        )
        return accuracies, precision

    def _detector_characteristics(
        self,
        detector: DetectorResult,
        tracker: str,
        limits: Limits,
        observer: FeatureObserver,
        references: Mapping[str, DetectorResult],
    ) -> bool:
        if detector.precision == REFERENCE_PRECISION:
            return False
        reference = references[detector.size]
        accuracies = {
            precision: self._accuracies(limits, self._tracked_of(detector.size, precision, tracker), observer)
            for precision in (REFERENCE_PRECISION, CANDIDATE_PRECISION)
        }
        for precision, values in accuracies.items():
            self._ports.record("detector_characteristics", {"size": detector.size, "precision": precision}, values)
        chosen = choose_precision(
            PrecisionResult(REFERENCE_PRECISION, reference.average_precision, accuracies[REFERENCE_PRECISION]),
            PrecisionResult(CANDIDATE_PRECISION, detector.average_precision, accuracies[CANDIDATE_PRECISION]),
        )
        return chosen == REFERENCE_PRECISION

    def _confidence_stage(
        self, limits: Limits, tracked: list[TrackedFrames], observer: FeatureObserver
    ) -> tuple[dict[str, tuple[ConfidencePoint, ...]], dict[str, ConfidenceChoice], list[Reading]]:
        observed = observe_scenarios(self._truths, tracked, self._frames_of, {0: limits}, observer)[0]
        readings = readings_by_scenario(self._truths, observed)
        curves: dict[str, tuple[ConfidencePoint, ...]] = {}
        choices: dict[str, ConfidenceChoice] = {}
        for name in CONFIDENCE_FEATURES:
            curve = confidence_curve(
                [reading for reading in readings if reading.feature == name],
                name,
                self._plan.confidence_grid,
                balanced=name == CARGO,
            )
            curves[name] = tuple(curve)
            choices[name] = choose_confidence(curve)
            for point in curve:
                self._ports.record(
                    "confidence",
                    {"feature": name, "threshold": point.value},
                    {
                        "accuracy_when_observed": point.accuracy_when_observed,
                        "not_observed_rate": point.not_observed_rate,
                    },
                )
        return curves, choices, readings

    def _final_stage(
        self,
        detector: DetectorResult,
        tracker: str,
        siglip_precision: str,
        phrases: Mapping[Feature, tuple[str, ...]],
        limits: Limits,
        tracked: list[TrackedFrames],
        observer: FeatureObserver,
    ) -> FinalMeasurement:
        selection = observe_scenarios(self._truths, tracked, self._frames_of, {0: limits}, observer)[0]
        in_selection = sum(len(passages) for passages in selection)
        runs: list[FinalRun] = []
        for repeat in range(FINAL_REPEATS):
            run = self._full_flow(detector, tracker, siglip_precision, phrases, limits)
            runs.append(run)
            self._ports.record(
                "final",
                {"repeat": repeat, "size": detector.size, "precision": detector.precision},
                {
                    "frames_per_second": run.frames_per_second,
                    "peak_memory_gigabytes": run.peak_memory_gigabytes,
                    "passages": float(run.passages),
                },
            )
        return FinalMeasurement(tuple(runs), in_selection)

    def _full_flow(
        self,
        detector: DetectorResult,
        tracker: str,
        siglip_precision: str,
        phrases: Mapping[Feature, tuple[str, ...]],
        limits: Limits,
    ) -> FinalRun:
        probes = self._ports.probes
        probes.release()
        loaded_detector = self._ports.detector(detector.size, detector.precision, self._plan.pipeline_threshold)
        observer = self._ports.observer(siglip_precision).with_phrases(phrases)
        self._warm_up(loaded_detector)
        probes.reset_memory()
        started = probes.clock()
        frames = 0
        passages = 0
        for truth in self._truths:
            source = self._ports.source_of(truth)
            result = process_video(
                source,
                loaded_detector,
                self._ports.tracker(tracker, truth.frames_per_second),
                observer,
                limits,
                probes.clock,
            )
            frames += result.frames
            passages += len(result.indexed.passages)
        seconds = probes.clock() - started
        peak = probes.peak_memory_bytes() or 0
        return FinalRun(frames / seconds, peak / BYTES_PER_GIGABYTE, passages)

    def _measure_speed(self, size: str, precision: str) -> tuple[float, float]:
        probes = self._ports.probes
        probes.release()
        detector = self._ports.detector(size, precision, self._plan.pipeline_threshold)
        observer = self._ports.observer(REFERENCE_PRECISION)
        self._warm_up(detector)
        probes.reset_memory()
        started = probes.clock()
        frames = 0
        for truth in self._truths:
            tracker = self._ports.tracker(self._plan.trackers[0], truth.frames_per_second)
            tracker.reset()
            for batch in itertools.batched(self._frames_of(truth), FRAME_BATCH_SIZE, strict=False):
                for found in detector.detect(list(batch)):
                    tracker.update(found)
                frames += len(batch)
        seconds = probes.clock() - started
        peak = probes.peak_memory_bytes() or 0
        del observer
        return frames / seconds, peak / BYTES_PER_GIGABYTE

    def _breakdown(self, readings: Sequence[Reading]) -> dict[str, dict[str, GroupScore]]:
        return scores_by_group(readings, balanced=[CARGO])

    def _warm_up(self, detector: Detector) -> None:
        first = itertools.islice(self._frames_of(self._truths[0]), FRAME_BATCH_SIZE)
        detector.detect(list(first))

    def _recordings_of(self, size: str, precision: str) -> list[Recording]:
        cached = self._recordings.get((size, precision))
        if cached is not None:
            return cached
        detector: Detector | None = None
        recordings: list[Recording] = []
        for truth in self._truths:
            key = {
                "video_sha256": self._video_hashes[truth.name],
                "size": size,
                "precision": precision,
                "floor": self._plan.score_floor,
            }
            path = self._cache_dir / "recordings" / f"{size}-{precision}-{truth.name}.json"
            recording = load_recording(path, key)
            if recording is None:
                self._ports.probes.release()
                detector = detector or self._ports.detector(size, precision, self._plan.score_floor)
                recording = record(self._ports.source_of(truth), detector, self._plan.score_floor)
                save_recording(path, recording, key)
            self._check_alignment(truth, len(recording.frames))
            recordings.append(recording)
        self._recordings[(size, precision)] = recordings
        return recordings

    def _check_alignment(self, truth: ScenarioTruth, frame_count: int) -> None:
        info = self._ports.source_of(truth).info()
        check_alignment(truth, info.width, info.height, frame_count, info.frames_per_second)

    def _tracked_of(self, size: str, precision: str, tracker: str) -> list[TrackedFrames]:
        cached = self._tracked.get((size, precision, tracker))
        if cached is not None:
            return cached
        tracked = [
            track_recording(
                recording, self._ports.tracker(tracker, truth.frames_per_second), self._plan.pipeline_threshold
            )
            for truth, recording in zip(self._truths, self._recordings_of(size, precision), strict=True)
        ]
        self._tracked[(size, precision, tracker)] = tracked
        return tracked

    def _frames_of(self, truth: ScenarioTruth) -> Iterator[Frame]:
        return self._ports.source_of(truth).frames()

    def _accuracies(self, limits: Limits, tracked: list[TrackedFrames], observer: FeatureObserver) -> dict[str, float]:
        observed = observe_scenarios(self._truths, tracked, self._frames_of, {0: limits}, observer)[0]
        return accuracies_of(readings_by_scenario(self._truths, observed))

    def _limits_with(self, formation: FormationResult, crop: CropResult) -> Limits:
        return Limits(
            formation.close_delay_seconds,
            formation.min_frames,
            crop.border_margin_pixels,
            crop.min_crop_width_pixels,
            crop.min_crop_interval_seconds,
            0.0,
            0.0,
            0.0,
            0.0,
        )

    def _final_limits(self, limits: Limits, choices: Mapping[str, ConfidenceChoice]) -> Limits:
        return Limits(
            limits.track_close_delay_seconds,
            limits.min_track_frames,
            limits.border_margin_pixels,
            limits.min_crop_width_pixels,
            limits.min_crop_interval_seconds,
            choices[TYPE].value,
            choices[BODY_STYLE].value,
            choices[COLOR].value,
            choices[CARGO].value,
        )

    def _observer_with(
        self, siglip_precision: str, phrases: Mapping[Feature, tuple[str, ...]], phrased: CachedObserver
    ) -> FeatureObserver:
        if siglip_precision == REFERENCE_PRECISION:
            return phrased
        return CachedObserver(self._ports.observer(siglip_precision).with_phrases(phrases))


def thresholded_by_feature(readings: Sequence[Reading], limits: Limits) -> list[Reading]:
    thresholds = {
        TYPE: limits.type_confidence,
        BODY_STYLE: limits.body_style_confidence,
        COLOR: limits.color_confidence,
        CARGO: limits.cargo_confidence,
    }
    kept: list[Reading] = []
    for name, value in thresholds.items():
        kept += thresholded([reading for reading in readings if reading.feature == name], value)
    return kept
