from collections.abc import Callable, Generator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from argos.evaluation.domain.ground_truth import CameraModel, OrientedBox, SensorFrame, VehicleSolid
from argos.evaluation.domain.junction import CameraPose, StopPoint
from argos.evaluation.domain.planner import PlannedVehicle, ScenarioPlan
from argos.evaluation.domain.scenario import Usage
from argos.evaluation.domain.traffic import TrafficFailures
from argos.evaluation.domain.views import View
from argos.evaluation.generator.ports import CargoTrial, Shot

WIDTH, HEIGHT = 640, 360
CAMERA = CameraModel(WIDTH, HEIGHT, 90.0)
FRAMES_PER_TURN = 40
FRAMES_IN_VIEW = 20
DISTANCE = 10.0
ROAD, CAR, PROP, POLE, LIGHT = 1, 14, 21, 6, 7


def light_box(forward: float, right: float, up: float) -> tuple[tuple[float, float, float], ...]:
    return tuple(
        (forward + step_forward, right + step_right, up + step_up)
        for step_forward in (-0.2, 0.2)
        for step_right in (-0.2, 0.2)
        for step_up in (-0.5, 0.5)
    )


FAKE_STOPS = tuple(
    StopPoint(
        number, number, (100.0 * number, 0.0, 0.0), (1.0, 0.0, 0.0), (light_box(100.0 * number + 25.0, 4.0, 5.0),), -1
    )
    for number in range(1, 5)
)
GLASS = (60, 50, 40, 255)
CARGO_ROWS = slice(132, 147)
FLOATING_CARGO_ROWS = slice(112, 127)


def body(width: float) -> OrientedBox:
    return OrientedBox((DISTANCE + 0.5, 0.0, 0.0), ((0.5, 0.0, 0.0), (0.0, width / 2, 0.0), (0.0, 0.0, 1.0)))


CARGO = OrientedBox((DISTANCE, 0.0, 1.25), ((0.2, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 0.25)))


def paint(frame: SensorFrame, rows: slice, columns: slice, tag: int, instance: int, depth: float) -> None:
    frame.tags[rows, columns] = tag
    frame.instances[rows, columns] = instance
    frame.depth[rows, columns] = depth


class FakeRecording:
    def __init__(
        self,
        plan: ScenarioPlan,
        fail_at: int | None,
        hidden: set[str],
        crash: Callable[[], None],
        parked_vehicle: bool,
    ) -> None:
        self.occluder: int | None = None
        self.cargo_rows = CARGO_ROWS
        self.unavailable_model: str | None = None
        self.traffic = TrafficFailures()
        self.stops: tuple[StopPoint, ...] = FAKE_STOPS
        self.blocked_stages = 0
        self.unplaceable_stages = 0
        self.staged: list[StopPoint] = []
        self.filmed: list[StopPoint] = []
        self.tried: list[str] = []
        self.tried_before_recording = True
        self.moved_with_cargo = 6.0
        self.sunk_cargo = False
        self.hidden_in_trial = False
        self.occluded_in_trial = False
        self.trials_fail = False
        self._recording_started = False
        self._parked_vehicle = parked_vehicle
        self.camera = CAMERA
        self.details: Mapping[str, object] = {"spot": plan.spot_choice}
        self._plan = plan
        self._fail_at = fail_at
        self._hidden = hidden
        self._crash = crash
        self._vehicle_width = 6.0 if plan.definition.usage == Usage.SHOWCASE else 3.0

    def shots(self) -> Iterator[Shot]:
        total = self._plan.definition.duration_seconds * self._plan.definition.frames_per_second
        picture = bytes(WIDTH * HEIGHT * 4)
        self._recording_started = True
        for index in range(total):
            if index == self._fail_at:
                self._crash()
            turn, position = divmod(index, FRAMES_PER_TURN)
            frame = self._scene()
            solids: list[VehicleSolid] = []
            if self._parked_vehicle:
                paint(frame, slice(20, 50), slice(20, 100), CAR, 9, 30.0)
            if turn < len(self._plan.vehicles) and position < FRAMES_IN_VIEW:
                vehicle = self._plan.vehicles[turn]
                solids.append(self._solid(vehicle))
                if vehicle.identity not in self._hidden:
                    self._draw(frame, vehicle, turn)
                self._occlude(frame, position)
            yield Shot(picture, frame, tuple(solids))

    def portrait(self, model: str, rgb: tuple[int, int, int]) -> Shot:
        if model == self.unavailable_model:
            raise RuntimeError(f"{model} could not be placed")
        frame = self._empty_frame()
        paint(frame, slice(148, 212), slice(272, 368), CAR, 1, DISTANCE)
        picture = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
        picture[148:212, 272:368] = (rgb[2], rgb[1], rgb[0], 255)
        picture[150:170, 290:350] = GLASS
        return Shot(picture.tobytes(), frame, (VehicleSolid("portrait", body(3.0), None),))

    def try_cargo(self, vehicle: PlannedVehicle) -> CargoTrial | None:
        self.tried.append(vehicle.identity)
        self.tried_before_recording = self.tried_before_recording and not self._recording_started
        if self.trials_fail:
            return None
        frame = self._empty_frame()
        if not self.hidden_in_trial:
            self._draw(frame, vehicle, 0)
        if self.occluded_in_trial:
            paint(frame, slice(140, 220), slice(343, 400), POLE, 900, DISTANCE - 2.0)
        return CargoTrial(Shot(bytes(WIDTH * HEIGHT * 4), frame, (self._solid(vehicle),)), self.moved_with_cargo)

    def stop_points(self) -> Sequence[StopPoint]:
        return self.stops

    def stage(self, stop: StopPoint, pose: CameraPose, vehicle: PlannedVehicle) -> Shot | None:
        self.staged.append(stop)
        if len(self.staged) <= self.unplaceable_stages:
            return None
        frame = self._empty_frame()
        frame.tags[:] = LIGHT
        if len(self.staged) > self.blocked_stages:
            self._draw(frame, vehicle, 0)
        return Shot(bytes(WIDTH * HEIGHT * 4), frame, (self._solid(vehicle),))

    def film_at(self, stop: StopPoint, pose: CameraPose) -> None:
        self.filmed.append(stop)

    def alone(self, shot_index: int, identity: str) -> SensorFrame:
        turn = shot_index // FRAMES_PER_TURN
        assert self._plan.vehicles[turn].identity == identity
        frame = self._empty_frame()
        self._draw(frame, self._plan.vehicles[turn], turn)
        if self.occluder != CAR:
            self._occlude(frame, shot_index % FRAMES_PER_TURN)
        return frame

    def _occlude(self, frame: SensorFrame, position: int) -> None:
        if self.occluder is not None and position < FRAMES_IN_VIEW // 2:
            paint(frame, slice(140, 220), slice(343, 400), self.occluder, 900, DISTANCE - 2.0)

    def _scene(self) -> SensorFrame:
        frame = self._empty_frame()
        if self.filmed:
            frame.tags[:] = LIGHT
        return frame

    def _empty_frame(self) -> SensorFrame:
        return SensorFrame(
            np.full((HEIGHT, WIDTH), ROAD, dtype=np.uint8),
            np.zeros((HEIGHT, WIDTH), dtype=np.uint32),
            np.full((HEIGHT, WIDTH), 100.0, dtype=np.float32),
        )

    def _solid(self, vehicle: PlannedVehicle) -> VehicleSolid:
        return VehicleSolid(vehicle.identity, body(self._vehicle_width), CARGO if vehicle.cargo else None)

    def _draw(self, frame: SensorFrame, vehicle: PlannedVehicle, turn: int) -> None:
        half = round(self._vehicle_width / 2 * CAMERA.focal_length / DISTANCE)
        paint(frame, slice(148, 212), slice(320 - half, 320 + half), CAR, turn + 100, DISTANCE)
        if vehicle.cargo and not self.sunk_cargo:
            paint(frame, self.cargo_rows, slice(290, 350), PROP, turn + 500, DISTANCE - 0.2)


class MachineCrashError(RuntimeError):
    pass


def raise_crash() -> None:
    raise MachineCrashError("the machine went down")


class FakeSimulator:
    def __init__(
        self,
        fail_at: int | None = None,
        hidden: set[str] | None = None,
        crash: Callable[[], None] = raise_crash,
        parked_vehicle: bool = False,
        broken_view: View | None = None,
        unavailable_model: str | None = None,
        recordings_before_failure: int | None = None,
        occluder: int | None = None,
        floating_cargo: bool = False,
        traffic: TrafficFailures | None = None,
        stops: tuple[StopPoint, ...] = FAKE_STOPS,
        blocked_stages: int = 0,
        unplaceable_stages: int = 0,
        moved_with_cargo: float = 6.0,
        sunk_cargo: bool = False,
        hidden_in_trial: bool = False,
        occluded_in_trial: bool = False,
        trials_fail: bool = False,
    ) -> None:
        self.moved_with_cargo = moved_with_cargo
        self.sunk_cargo = sunk_cargo
        self.hidden_in_trial = hidden_in_trial
        self.occluded_in_trial = occluded_in_trial
        self.trials_fail = trials_fail
        self.traffic = traffic or TrafficFailures()
        self.stops = stops
        self.blocked_stages = blocked_stages
        self.unplaceable_stages = unplaceable_stages
        self.recorded: list[FakeRecording] = []
        self.floating_cargo = floating_cargo
        self.occluder = occluder
        self.broken_view = broken_view
        self.unavailable_model = unavailable_model
        self.recordings_before_failure = recordings_before_failure
        self.parked_vehicle = parked_vehicle
        self.fail_at = fail_at
        self.hidden = hidden or set()
        self.crash = crash
        self.views: list[View] = []

    def versions(self) -> Mapping[str, str]:
        return {"carla_server": "fake"}

    @contextmanager
    def record(self, plan: ScenarioPlan, view: View) -> Generator[FakeRecording]:
        self.views.append(view)
        if self.recordings_before_failure is not None and len(self.views) > self.recordings_before_failure:
            raise MachineCrashError("the simulator is gone")
        if view == self.broken_view:
            raise MachineCrashError("this camera could not be set up")
        recording = FakeRecording(plan, self.fail_at, self.hidden, self.crash, self.parked_vehicle)
        recording.occluder = self.occluder
        recording.unavailable_model = self.unavailable_model
        recording.traffic = self.traffic
        recording.stops = self.stops
        recording.blocked_stages = self.blocked_stages
        recording.unplaceable_stages = self.unplaceable_stages
        recording.moved_with_cargo = self.moved_with_cargo
        recording.sunk_cargo = self.sunk_cargo
        recording.hidden_in_trial = self.hidden_in_trial
        recording.occluded_in_trial = self.occluded_in_trial
        recording.trials_fail = self.trials_fail
        self.recorded.append(recording)
        if self.floating_cargo:
            recording.cargo_rows = FLOATING_CARGO_ROWS
        yield recording


class FakeVideo:
    def __init__(self, destination: Path, width: int, height: int, frames_per_second: int) -> None:
        self.destination = destination
        self.settings = (width, height, frames_per_second)
        self.frames = 0

    def write(self, bgra: bytes) -> None:
        self.frames += 1

    def finish(self) -> None:
        self.destination.write_bytes(f"{self.frames} frames".encode())
