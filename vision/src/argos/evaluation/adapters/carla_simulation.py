import platform
import queue
import time
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Self

import carla

from argos.evaluation.adapters import carla_appearance, carla_roof, carla_traffic
from argos.evaluation.adapters.carla_world import four_wheel_models
from argos.evaluation.probe.ports import AppearanceTrial, Catalogue, FrameSink, Recording, RoofCapture, TrafficRun

CALL_TIMEOUT_SECONDS = 60.0
RETRY_SECONDS = 5.0
FIXED_STEP_SECONDS = 0.05
FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080
WARM_UP_TICKS = 40
FRAME_WAIT_SECONDS = 60.0
CAMERA_HEIGHT_METERS = 6.0
CAMERA_PITCH_DEGREES = -20.0
BOX_PROP_WORDS = ("box", "case", "bag")


class CarlaSimulation:
    def __init__(self, client: carla.Client) -> None:
        self._client = client

    @classmethod
    def connect(cls, host: str, port: int, deadline_seconds: float) -> Self:
        deadline = time.monotonic() + deadline_seconds
        while True:
            client = carla.Client(host, port)
            client.set_timeout(CALL_TIMEOUT_SECONDS)
            try:
                client.get_server_version()
                return cls(client)
            except RuntimeError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(RETRY_SECONDS)

    @property
    def _world(self) -> carla.World:
        return self._client.get_world()

    def versions(self) -> Mapping[str, str]:
        return {
            "python": platform.python_version(),
            "carla_client": self._client.get_client_version(),
            "carla_server": self._client.get_server_version(),
        }

    def catalogue(self) -> Catalogue:
        library = self._world.get_blueprint_library()
        vehicles = {
            blueprint.id: sorted(attribute.id for attribute in blueprint if attribute.is_modifiable)
            for blueprint in library.filter("vehicle.*")
        }
        props = sorted(
            blueprint.id
            for blueprint in library.filter("static.prop.*")
            if any(word in blueprint.id for word in BOX_PROP_WORDS)
        )
        return Catalogue(self._world.get_map().name, vehicles, props)

    def capture_frame(self, destination: Path) -> None:
        blueprint = self._world.get_blueprint_library().find("sensor.camera.rgb")
        blueprint.set_attribute("image_size_x", str(FRAME_WIDTH))
        blueprint.set_attribute("image_size_y", str(FRAME_HEIGHT))
        frames: queue.Queue[carla.Image] = queue.Queue()
        with self._synchronous():
            camera = self._world.spawn_actor(blueprint, self._viewpoint())
            assert isinstance(camera, carla.Sensor)
            try:
                camera.listen(frames.put)
                image = self._latest_frame(frames)
                image.save_to_disk(str(destination))
            finally:
                camera.stop()
                camera.destroy()

    def objects_added_by_vehicle(self, model: str) -> Sequence[str]:
        with self._synchronous():
            before = set(self._world.get_names_of_all_objects())
            blueprint = self._world.get_blueprint_library().find(model)
            vehicle = self._world.spawn_actor(blueprint, self._world.get_map().get_spawn_points()[0])
            try:
                self._world.tick()
                return sorted(set(self._world.get_names_of_all_objects()) - before)
            finally:
                vehicle.destroy()

    def record_scenario(self, cameras: int, seconds: float, sink: FrameSink, wall_limit_seconds: float) -> Recording:
        return carla_traffic.record_scenario(self._client, cameras, seconds, sink, wall_limit_seconds)

    def capture_roof_pairs(self, pairs: int, folder: Path, props: Sequence[str]) -> RoofCapture:
        return carla_roof.capture_roof_pairs(self._world, pairs, folder, props)

    def models_with_four_wheels(self) -> Sequence[str]:
        return four_wheel_models(self._world)

    def trial_appearance(self, model: str, items: Sequence[str], folder: Path) -> Sequence[AppearanceTrial]:
        return carla_appearance.trial_appearance(self._world, model, items, folder)

    def drive_traffic(self, seed: int, seconds: float, vehicles: int) -> TrafficRun:
        return carla_traffic.drive_traffic(self._client, seed, seconds, vehicles)

    def capture_plate_views(self, model: str, folder: Path) -> Sequence[str]:
        return carla_appearance.capture_plate_views(self._world, model, folder)

    def _viewpoint(self) -> carla.Transform:
        start = self._world.get_map().get_spawn_points()[0]
        location = carla.Location(start.location.x, start.location.y, start.location.z + CAMERA_HEIGHT_METERS)
        return carla.Transform(location, carla.Rotation(CAMERA_PITCH_DEGREES, start.rotation.yaw, 0.0))

    def _latest_frame(self, frames: "queue.Queue[carla.Image]") -> carla.Image:
        for _ in range(WARM_UP_TICKS):
            self._world.tick()
        image = frames.get(timeout=FRAME_WAIT_SECONDS)
        while not frames.empty():
            image = frames.get()
        return image

    @contextmanager
    def _synchronous(self) -> Generator[None]:
        original = self._world.get_settings()
        settings = self._world.get_settings()
        settings.synchronous_mode = True
        settings.fixed_delta_seconds = FIXED_STEP_SECONDS
        self._world.apply_settings(settings)
        try:
            yield
        finally:
            self._world.apply_settings(original)
