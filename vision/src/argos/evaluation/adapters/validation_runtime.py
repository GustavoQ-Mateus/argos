import gc
import time
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import structlog
import torch

from argos.evaluation.adapters.validation_scenarios import AdmittedScenario
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth
from argos.evaluation.validation.runner import Ports, Probes
from argos.evaluation.validation.stages import PhraseObserver
from argos.platform.experiments.collectors import Collectors
from argos.platform.experiments.metadata import Parameter, build_metadata
from argos.platform.experiments.tracker import ExperimentTracker
from argos.vision.adapters import gpu_memory
from argos.vision.adapters.limits_file import read_document, read_settings
from argos.vision.adapters.tracker_adapter import TrackerAdapter
from argos.vision.assembly import load_detector, load_observer, open_source
from argos.vision.domain.ports import Detector, FrameSource, Tracker

RUN_TYPE = "validation"
RUN_SEED = 0
STAGE_PARAMETER = "stage"


def tracker_defaults(provisional: Path) -> dict[str, dict[str, float]]:
    document = read_document(provisional)
    defaults: dict[str, dict[str, float]] = {}
    for name, group in document["tracker"].items():
        settings = read_settings(group, f"tracker.{name}")
        defaults[name] = {key: setting.value for key, setting in settings.items() if setting.value is not None}
    return defaults


def release_video_memory() -> None:
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def build_ports(
    data_dir: Path,
    scenarios: Mapping[str, AdmittedScenario],
    defaults: Mapping[str, Mapping[str, float]],
    experiments: ExperimentTracker,
    collectors: Collectors,
    extra_parameters: Mapping[str, Parameter] | None = None,
) -> Ports:
    logger = structlog.get_logger()

    def source_of(truth: ScenarioTruth) -> FrameSource:
        return open_source(data_dir, scenarios[truth.name].video.path, truth.name)

    def detector(size: str, precision: str, threshold: float) -> Detector:
        return load_detector(data_dir, size, precision, threshold)

    def tracker(name: str, frames_per_second: float) -> Tracker:
        return TrackerAdapter.build(name, frames_per_second, defaults[name])

    def observer(precision: str) -> PhraseObserver:
        return cast(PhraseObserver, load_observer(data_dir, precision))

    def record(stage: str, parameters: Mapping[str, Parameter], metrics: Mapping[str, float]) -> None:
        logger.info("validation_step", stage=stage, **parameters, **metrics)
        metadata = build_metadata(
            RUN_TYPE, RUN_SEED, {STAGE_PARAMETER: stage, **(extra_parameters or {}), **parameters}, collectors
        )
        with experiments.run(metadata) as run:
            run.log_metrics(metrics)

    probes = Probes(
        clock=time.perf_counter,
        reset_memory=gpu_memory.reset_peak_video_memory,
        peak_memory_bytes=gpu_memory.peak_video_memory_bytes,
        release=release_video_memory,
    )
    return Ports(source_of, detector, tracker, observer, record, probes)
