from collections.abc import Iterator, Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from argos.evaluation.domain.ground_truth import CameraModel, SensorFrame, VehicleSolid
from argos.evaluation.domain.junction import CameraPose, StopPoint
from argos.evaluation.domain.planner import PlannedVehicle, ScenarioPlan
from argos.evaluation.domain.traffic import TrafficFailures
from argos.evaluation.domain.views import View


@dataclass(frozen=True)
class Shot:
    bgra: bytes
    sensors: SensorFrame
    vehicles: tuple[VehicleSolid, ...]


@dataclass(frozen=True, slots=True)
class CargoTrial:
    shot: Shot
    moved_meters: float


class Recording(Protocol):
    @property
    def camera(self) -> CameraModel: ...

    @property
    def details(self) -> Mapping[str, object]: ...

    @property
    def traffic(self) -> TrafficFailures: ...

    def shots(self) -> Iterator[Shot]: ...

    def alone(self, shot_index: int, identity: str) -> SensorFrame: ...

    def portrait(self, model: str, rgb: tuple[int, int, int]) -> Shot: ...

    def try_cargo(self, vehicle: PlannedVehicle) -> CargoTrial | None: ...

    def stop_points(self) -> Sequence[StopPoint]: ...

    def stage(self, stop: StopPoint, pose: CameraPose, vehicle: PlannedVehicle) -> Shot | None: ...

    def film_at(self, stop: StopPoint, pose: CameraPose) -> None: ...


class Simulator(Protocol):
    def versions(self) -> Mapping[str, str]: ...

    def record(self, plan: ScenarioPlan, view: View) -> AbstractContextManager[Recording]: ...


class VideoWriter(Protocol):
    def write(self, bgra: bytes) -> None: ...

    def finish(self) -> None: ...


class OpenVideo(Protocol):
    def __call__(self, destination: Path, width: int, height: int, frames_per_second: int) -> VideoWriter: ...
