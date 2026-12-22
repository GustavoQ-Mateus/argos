import math
import queue
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from types import TracebackType
from typing import Self

import carla

FIXED_STEP_SECONDS = 0.05
FRAME_WAIT_SECONDS = 60.0
WARM_UP_TICKS = 6
FOUR_WHEELS = 4


def progress(message: str) -> None:
    print(f"{datetime.now(UTC):%H:%M:%S}Z {message}", flush=True)


@contextmanager
def synchronous(world: carla.World) -> Generator[None]:
    original = world.get_settings()
    settings = world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = FIXED_STEP_SECONDS
    world.apply_settings(settings)
    try:
        yield
    finally:
        world.apply_settings(original)


def four_wheel_models(world: carla.World) -> list[str]:
    library = world.get_blueprint_library()
    return sorted(
        blueprint.id
        for blueprint in library.filter("vehicle.*")
        if blueprint.has_attribute("number_of_wheels")
        and blueprint.get_attribute("number_of_wheels").as_int() == FOUR_WHEELS
    )


def look_at(origin: carla.Location, target: carla.Location) -> carla.Rotation:
    dx, dy, dz = target.x - origin.x, target.y - origin.y, target.z - origin.z
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return carla.Rotation(pitch, math.degrees(math.atan2(dy, dx)), 0.0)


class Photographer:
    def __init__(self, world: carla.World, width: int, height: int, field_of_view: float) -> None:
        self.width = width
        self.height = height
        self.field_of_view = field_of_view
        self._world = world
        self._frames: queue.Queue[carla.Image] = queue.Queue()
        self._camera: carla.Sensor | None = None

    def __enter__(self) -> Self:
        blueprint = self._world.get_blueprint_library().find("sensor.camera.rgb")
        blueprint.set_attribute("image_size_x", str(self.width))
        blueprint.set_attribute("image_size_y", str(self.height))
        blueprint.set_attribute("fov", str(self.field_of_view))
        camera = self._world.spawn_actor(blueprint, carla.Transform())
        assert isinstance(camera, carla.Sensor)
        camera.listen(self._frames.put)
        self._camera = camera
        return self

    def __exit__(
        self, error_type: type[BaseException] | None, error: BaseException | None, trace: TracebackType | None
    ) -> None:
        if self._camera is not None:
            self._camera.stop()
            self._camera.destroy()

    def shoot(self, transform: carla.Transform) -> carla.Image:
        assert self._camera is not None
        self._camera.set_transform(transform)
        frame = 0
        for _ in range(WARM_UP_TICKS):
            frame = self._world.tick()
        image = self._frames.get(timeout=FRAME_WAIT_SECONDS)
        while image.frame < frame:
            image = self._frames.get(timeout=FRAME_WAIT_SECONDS)
        return image
