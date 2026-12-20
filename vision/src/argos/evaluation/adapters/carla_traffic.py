import queue
import random
import time

import carla

from argos.evaluation.adapters.carla_world import FIXED_STEP_SECONDS, four_wheel_models
from argos.evaluation.probe.ports import FrameSink, Recording, TrafficRun
from argos.evaluation.probe.positions import Position

TRAFFIC_MANAGER_PORT = 8000
SCENARIO_SEED = 7
RECORDING_VEHICLES = 30
RECORDING_FRAME_WIDTH = 1920
RECORDING_FRAME_HEIGHT = 1080
RECORDING_FIELD_OF_VIEW = 90.0
SENSOR_TICK_SECONDS = 0.1
CAMERA_HEIGHT_METERS = 6.0
CAMERA_PITCH_DEGREES = -25.0
FRAME_WAIT_SECONDS = 20.0
TICKS_PER_FRAME = round(SENSOR_TICK_SECONDS / FIXED_STEP_SECONDS)
SETTLE_TICKS = 40


def drive_traffic(client: carla.Client, seed: int, seconds: float, vehicles: int) -> TrafficRun:
    original = client.get_world().get_settings()
    settings = client.get_world().get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = FIXED_STEP_SECONDS
    collisions = hasattr(settings, "deterministic_collisions")
    if collisions:
        settings.deterministic_collisions = True
    client.get_world().apply_settings(settings)
    client.reload_world(False)
    world = client.get_world()
    manager = client.get_trafficmanager(TRAFFIC_MANAGER_PORT)
    manager.set_synchronous_mode(True)
    manager.set_random_device_seed(seed)
    spawned = spawn_traffic(world, manager, seed, vehicles)
    frames: list[tuple[Position, ...]] = []
    try:
        for _ in range(round(seconds / FIXED_STEP_SECONDS)):
            world.tick()
            frames.append(positions_of(spawned))
    finally:
        destroy_all(spawned)
        manager.set_synchronous_mode(False)
        world.apply_settings(original)
    return TrafficRun(frames, collisions)


def positions_of(spawned: list[carla.Vehicle]) -> tuple[Position, ...]:
    return tuple((location.x, location.y, location.z) for location in (vehicle.get_location() for vehicle in spawned))


def spawn_traffic(world: carla.World, manager: carla.TrafficManager, seed: int, count: int) -> list[carla.Vehicle]:
    chooser = random.Random(seed)
    models = four_wheel_models(world)
    points = world.get_map().get_spawn_points()
    chosen = chooser.sample(range(len(points)), min(count, len(points)))
    spawned: list[carla.Vehicle] = []
    for index in chosen:
        blueprint = world.get_blueprint_library().find(chooser.choice(models))
        vehicle = world.try_spawn_actor(blueprint, points[index])
        if isinstance(vehicle, carla.Vehicle):
            vehicle.set_autopilot(True, manager.get_port())
            spawned.append(vehicle)
    return spawned


def destroy_all(actors: list[carla.Vehicle]) -> None:
    for actor in actors:
        actor.destroy()


def record_scenario(
    client: carla.Client, cameras: int, seconds: float, sink: FrameSink, wall_limit_seconds: float
) -> Recording:
    world = client.get_world()
    original = world.get_settings()
    settings = world.get_settings()
    settings.synchronous_mode = True
    settings.fixed_delta_seconds = FIXED_STEP_SECONDS
    world.apply_settings(settings)
    manager = client.get_trafficmanager(TRAFFIC_MANAGER_PORT)
    manager.set_synchronous_mode(True)
    manager.set_random_device_seed(SCENARIO_SEED)
    vehicles = spawn_traffic(world, manager, SCENARIO_SEED, RECORDING_VEHICLES)
    sensors, queues = place_cameras(world, cameras)
    frames_written, missed, aborted = 0, 0, False
    try:
        for _ in range(SETTLE_TICKS):
            world.tick()
        for queue_of in queues:
            drain(queue_of)
        started = time.perf_counter()
        for tick in range(1, round(seconds / FIXED_STEP_SECONDS) + 1):
            world.tick()
            if tick % TICKS_PER_FRAME:
                continue
            written, lost = collect(queues, sink)
            frames_written += 1 if written else 0
            missed += lost
            if time.perf_counter() - started > wall_limit_seconds:
                aborted = True
                break
        wall = time.perf_counter() - started
    finally:
        for sensor in sensors:
            sensor.stop()
            sensor.destroy()
        destroy_all(vehicles)
        manager.set_synchronous_mode(False)
        world.apply_settings(original)
    return Recording(cameras, frames_written, missed, wall, aborted)


def place_cameras(world: carla.World, cameras: int) -> tuple[list[carla.Sensor], list["queue.Queue[carla.Image]"]]:
    blueprint = world.get_blueprint_library().find("sensor.camera.rgb")
    blueprint.set_attribute("image_size_x", str(RECORDING_FRAME_WIDTH))
    blueprint.set_attribute("image_size_y", str(RECORDING_FRAME_HEIGHT))
    blueprint.set_attribute("fov", str(RECORDING_FIELD_OF_VIEW))
    blueprint.set_attribute("sensor_tick", str(SENSOR_TICK_SECONDS))
    points = world.get_map().get_spawn_points()
    sensors: list[carla.Sensor] = []
    queues: list[queue.Queue[carla.Image]] = []
    for camera in range(cameras):
        start = points[(camera * len(points)) // cameras]
        location = carla.Location(start.location.x, start.location.y, start.location.z + CAMERA_HEIGHT_METERS)
        sensor = world.spawn_actor(
            blueprint, carla.Transform(location, carla.Rotation(CAMERA_PITCH_DEGREES, start.rotation.yaw, 0.0))
        )
        assert isinstance(sensor, carla.Sensor)
        frames: queue.Queue[carla.Image] = queue.Queue()
        sensor.listen(frames.put)
        sensors.append(sensor)
        queues.append(frames)
    return sensors, queues


def drain(frames: "queue.Queue[carla.Image]") -> None:
    while not frames.empty():
        frames.get_nowait()


def collect(queues: list["queue.Queue[carla.Image]"], sink: FrameSink) -> tuple[bool, int]:
    lost = 0
    for camera, frames in enumerate(queues):
        try:
            sink.write(camera, bytes(frames.get(timeout=FRAME_WAIT_SECONDS).raw_data))
        except queue.Empty:
            lost += 1
    return lost < len(queues), lost
