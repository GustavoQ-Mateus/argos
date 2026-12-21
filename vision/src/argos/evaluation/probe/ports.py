from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from argos.evaluation.probe.crops import Crop
from argos.evaluation.probe.positions import Frame


@dataclass(frozen=True, slots=True)
class Catalogue:
    map_name: str
    vehicles: Mapping[str, Sequence[str]]
    box_props: Sequence[str]


@dataclass(frozen=True, slots=True)
class Recording:
    cameras: int
    frames_per_camera: int
    missed_frames: int
    wall_seconds: float
    aborted: bool


@dataclass(frozen=True, slots=True)
class RoofCapture:
    prop: str
    attachment: str
    prop_height_meters: float
    prop_sizes_meters: Mapping[str, tuple[float, float, float]]
    camera_distance_meters: float
    crops: Sequence[Crop]
    visible_shares: Sequence[float]
    skipped: Sequence[str]


@dataclass(frozen=True, slots=True)
class AppearanceTrial:
    model: str
    item: str
    candidates: Sequence[str]
    mechanism: str
    changed_share: float | None
    error: str | None
    parts: Sequence[str] = ()


@dataclass(frozen=True, slots=True)
class TrafficRun:
    frames: Sequence[Frame]
    deterministic_collisions: bool


@dataclass(frozen=True, slots=True)
class BuildInfo:
    version_text: str
    encoders_text: str
    command_flags: Sequence[str]


class ImageTextScorer(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def score(
        self, images: Sequence[Path], texts: Sequence[str], scales: Sequence[float] | None = None
    ) -> Sequence[Sequence[float]]: ...


class FrameSink(Protocol):
    def write(self, camera: int, frame: bytes) -> None: ...

    def finish(self) -> None: ...


class EncodingSink(FrameSink, Protocol):
    @property
    def blocked_seconds(self) -> float: ...

    def output_sizes(self) -> Mapping[str, int]: ...


class VideoTool(Protocol):
    def build_info(self) -> BuildInfo: ...

    def open_sink(self, cameras: int, folder: Path) -> EncodingSink: ...


class SmokeSimulator(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def catalogue(self) -> Catalogue: ...

    def capture_frame(self, destination: Path) -> None: ...

    def objects_added_by_vehicle(self, model: str) -> Sequence[str]: ...


class ScenarioRecorder(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def record_scenario(
        self, cameras: int, seconds: float, sink: FrameSink, wall_limit_seconds: float
    ) -> Recording: ...


class RoofPhotographer(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def capture_roof_pairs(self, pairs: int, folder: Path, props: Sequence[str]) -> RoofCapture: ...


class AppearanceLab(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def models_with_four_wheels(self) -> Sequence[str]: ...

    def trial_appearance(self, model: str, items: Sequence[str], folder: Path) -> Sequence[AppearanceTrial]: ...


class TrafficRepeater(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def drive_traffic(self, seed: int, seconds: float, vehicles: int) -> TrafficRun: ...


class PlatePhotographer(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def models_with_four_wheels(self) -> Sequence[str]: ...

    def capture_plate_views(self, model: str, folder: Path) -> Sequence[str]: ...


class ProbeSimulator(
    SmokeSimulator, ScenarioRecorder, RoofPhotographer, AppearanceLab, TrafficRepeater, PlatePhotographer, Protocol
): ...
