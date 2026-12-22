import gc
import itertools
import os
import random
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, cast

import numpy as np
import torch

from argos.evaluation.adapters.validation_scenarios import AdmittedScenario
from argos.evaluation.assessment.execution import OpenedSearch, Ports
from argos.evaluation.assessment.frozen_inputs import FrozenLimits
from argos.evaluation.validation.recording import Recording, record
from argos.evaluation.validation.runner import Probes
from argos.matching.domain.ports import PassageSource
from argos.vision import IndexedVideo
from argos.vision.adapters import gpu_memory
from argos.vision.adapters.rfdetr_detector import RfdetrDetector
from argos.vision.adapters.siglip_text import SiglipTextEncoder
from argos.vision.adapters.sqlite_index import SqliteIndex
from argos.vision.adapters.tracker_adapter import TrackerAdapter
from argos.vision.assembly import MODELS_FOLDER, load_detector, load_observer, open_source
from argos.vision.domain.features import Feature
from argos.vision.domain.ports import FeatureObserver, FrameSource, Tracker
from argos.vision.domain.process import FRAME_BATCH_SIZE, process_video
from argos.vision.domain.records import ProcessResult

INDEX_FOLDER: Final = "index-evaluation"
INDEX_SUFFIX: Final = ".sqlite"
CUBLAS_CONFIGURATION: Final = ":4096:8"
FEATURES: Final = {"body_style": Feature.BODY_STYLE, "color": Feature.COLOR, "cargo": Feature.CARGO}


@dataclass(frozen=True, slots=True)
class LoadedIndex:
    videos: tuple[IndexedVideo, ...]

    def load(self) -> tuple[IndexedVideo, ...]:
        return self.videos


def make_deterministic(seed: int) -> None:
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", CUBLAS_CONFIGURATION)
    random.seed(seed)
    np.random.seed(seed)
    runtime = cast(Any, torch)
    runtime.manual_seed(seed)
    runtime.use_deterministic_algorithms(True, warn_only=True)
    runtime.backends.cudnn.deterministic = True
    runtime.backends.cudnn.benchmark = False


def release_video_memory() -> None:
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


class RealPipeline:
    def __init__(
        self, data_dir: Path, scenarios: Mapping[str, AdmittedScenario], limits: FrozenLimits, score_floor: float
    ) -> None:
        self._data_dir = data_dir
        self._scenarios = scenarios
        self._limits = limits
        self._score_floor = score_floor
        resolved = limits.resolved
        self._detector = load_detector(
            data_dir, limits.detector_size, limits.detector_precision, resolved.detection_threshold
        )
        self._observer: FeatureObserver = load_observer(data_dir, limits.siglip_precision).with_phrases(
            {FEATURES[name]: phrases for name, phrases in limits.phrases.items()}
        )
        self._floor_detector: RfdetrDetector | None = None

    def warm_up(self, name: str) -> None:
        first = itertools.islice(self._source(name).frames(), FRAME_BATCH_SIZE)
        self._detector.detect(list(first))

    def process(self, name: str) -> ProcessResult:
        source = self._source(name)
        tracker = self.new_tracker(source.info().frames_per_second)
        return process_video(source, self._detector, tracker, self._observer, self._limits.resolved.limits)

    def record(self, name: str) -> Recording:
        if self._floor_detector is None:
            self._floor_detector = load_detector(
                self._data_dir, self._limits.detector_size, self._limits.detector_precision, self._score_floor
            )
        return record(self._source(name), self._floor_detector, self._score_floor)

    def new_tracker(self, frames_per_second: float) -> Tracker:
        return TrackerAdapter.build(self._limits.tracker, frames_per_second, self._limits.resolved.tracker_parameters)

    def _source(self, name: str) -> FrameSource:
        return open_source(self._data_dir, self._scenarios[name].video.path, name)


def build_ports(
    data_dir: Path, scenarios: Mapping[str, AdmittedScenario], limits: FrozenLimits, score_floor: float
) -> Ports:
    index_folder = data_dir / INDEX_FOLDER
    stored: list[Path] = []

    def store(videos: Sequence[IndexedVideo]) -> None:
        stored.clear()
        for video in videos:
            path = index_folder / f"{video.video.camera_id}{INDEX_SUFFIX}"
            SqliteIndex(path).save(video)
            stored.append(path)

    def open_search() -> OpenedSearch:
        sources: tuple[PassageSource, ...] = tuple(LoadedIndex(SqliteIndex(path).load()) for path in stored)
        encoder = SiglipTextEncoder.load(data_dir / MODELS_FOLDER, limits.siglip_precision)
        return OpenedSearch(sources, encoder)

    probes = Probes(
        clock=time.perf_counter,
        reset_memory=gpu_memory.reset_peak_video_memory,
        peak_memory_bytes=gpu_memory.peak_video_memory_bytes,
        release=release_video_memory,
    )
    return Ports(RealPipeline(data_dir, scenarios, limits, score_floor), store, open_search, probes)
