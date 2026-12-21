import math
import platform
import queue
import time
from collections.abc import Callable, Generator, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Self

import carla
import numpy as np

from argos.evaluation.domain.catalogue import PAINTS
from argos.evaluation.domain.ground_truth import CameraModel, OrientedBox, SensorFrame, Vector, VehicleSolid
from argos.evaluation.domain.junction import (
    TARGET_NEVER_STOPPED,
    CameraPose,
    LightCycle,
    LightPhase,
    StopPoint,
    stopped_car_center_along,
)
from argos.evaluation.domain.planner import PRE_ROLL_SECONDS, PlannedVehicle, Role, ScenarioPlan
from argos.evaluation.domain.roof import PropBox, box_on_roof, roof_load
from argos.evaluation.domain.scenario import Usage, Weather
from argos.evaluation.domain.traffic import TrafficFailures, free_to_move, gives_up_on_the_entry, stopped_vehicles
from argos.evaluation.domain.views import View, lies_flat
from argos.evaluation.generator.ports import CargoTrial, Shot

CALL_TIMEOUT_SECONDS = 120.0
RETRY_SECONDS = 5.0
FRAME_WAIT_SECONDS = 60.0
TRAFFIC_MANAGER_PORT = 8000
FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080
MEASURED_STEP_SECONDS = 0.05
UPSTREAM_CHOICES_METERS = (60.0, 45.0, 32.0)
DOWNSTREAM_METERS = 20.0
WALK_STEP_METERS = 2.0
STRAIGHT_LIMIT_DEGREES = 5.0
ENTRY_MARGIN_METERS = 4.0
EXIT_METERS = 14.0
PATH_STEP_METERS = 5.0
PATH_POINTS = 30
SPAWN_LIFT_METERS = 0.3
SPEED_KILOMETERS_PER_HOUR = 25.0
FOLLOWING_DISTANCE_METERS = 4.0
JUNCTION_EXIT_METERS = 60.0
JUNCTION_SEARCH_METERS = 20.0
SAME_APPROACH_METERS = 12.0
TRAFFIC_LIGHTS = "traffic.traffic_light*"
MEASURE_HEIGHT_METERS = 40.0
AIM_HEIGHT_METERS = 0.8
ALONE_LIFT_METERS = 0.05
ALONE_WARM_UP_TICKS = 6
PORTRAIT_SETTLE_TICKS = 40
PORTRAIT_TICKS = 10
CARGO_SETTLE_SECONDS = 1.0
CARGO_DRIVE_SECONDS = 2.0
CARGO_THROTTLE = 0.5
BYTES_PER_PIXEL = 4
DEPTH_RANGE_METERS = 1000.0
DEPTH_LEVELS = 256**3 - 1
LYING_ROTATION = (0.0, 90.0, 90.0)
WEATHERS = {
    Weather.SUNNY: "ClearNoon",
    Weather.CLOUDY: "CloudyNoon",
    Weather.RAINY: "MidRainyNoon",
    Weather.NIGHT: "ClearNight",
}
SENSORS = ("sensor.camera.rgb", "sensor.camera.instance_segmentation", "sensor.camera.depth")


def vector_of(location: carla.Location) -> Vector:
    return (location.x, location.y, location.z)


def decode_sensors(segmentation: bytes, depth: bytes, width: int, height: int) -> SensorFrame:
    labels = np.frombuffer(segmentation, dtype=np.uint8).reshape(height, width, BYTES_PER_PIXEL)
    distances = np.frombuffer(depth, dtype=np.uint8).reshape(height, width, BYTES_PER_PIXEL).astype(np.uint32)
    packed = distances[:, :, 2] + distances[:, :, 1] * 256 + distances[:, :, 0] * 65536
    metres = (packed.astype(np.float64) / DEPTH_LEVELS * DEPTH_RANGE_METERS).astype(np.float32)
    instances = labels[:, :, 1].astype(np.uint32) + labels[:, :, 0].astype(np.uint32) * 256
    return SensorFrame(labels[:, :, 2].copy(), instances, metres)


def oriented_box(actor: carla.Actor, transform: carla.Transform, camera: carla.Transform) -> OrientedBox:
    world = np.asarray(transform.get_matrix())
    view = np.asarray(camera.get_inverse_matrix())
    box = actor.bounding_box
    center = view @ world @ np.array([box.location.x, box.location.y, box.location.z, 1.0])
    rotation = view[:3, :3] @ world[:3, :3]
    extents = (box.extent.x, box.extent.y, box.extent.z)
    axes = [rotation[:, axis] * extents[axis] for axis in range(3)]
    return OrientedBox(
        (float(center[0]), float(center[1]), float(center[2])),
        (
            (float(axes[0][0]), float(axes[0][1]), float(axes[0][2])),
            (float(axes[1][0]), float(axes[1][1]), float(axes[1][2])),
            (float(axes[2][0]), float(axes[2][1]), float(axes[2][2])),
        ),
    )


def has_volume(actor: carla.Actor) -> bool:
    extent = actor.bounding_box.extent
    return min(extent.x, extent.y, extent.z) > 0.0


def require_volume(actor: carla.Actor, name: str) -> None:
    if not has_volume(actor):
        raise RuntimeError(f"the simulator gives no bounding box for {name}, so it cannot be annotated")


def yaw_difference(first: float, second: float) -> float:
    return abs((first - second + 180.0) % 360.0 - 180.0)


def is_straight(
    start: carla.Waypoint, advance: Callable[[carla.Waypoint], Sequence[carla.Waypoint]], length: float
) -> bool:
    current = start
    for _ in range(round(length / WALK_STEP_METERS)):
        options = advance(current)
        if not options:
            return False
        current = options[0]
        turned = yaw_difference(current.transform.rotation.yaw, start.transform.rotation.yaw)
        if current.is_junction or turned > STRAIGHT_LIMIT_DEGREES:
            return False
    return True


def straight_spots(world_map: carla.Map) -> tuple[list[carla.Waypoint], float]:
    waypoints = [world_map.get_waypoint(point.location) for point in world_map.get_spawn_points()]
    for upstream in UPSTREAM_CHOICES_METERS:
        spots = [
            waypoint
            for waypoint in waypoints
            if not waypoint.is_junction
            and is_straight(waypoint, lambda current: current.previous(WALK_STEP_METERS), upstream)
            and is_straight(waypoint, lambda current: current.next(WALK_STEP_METERS), DOWNSTREAM_METERS)
        ]
        if spots:
            return spots, upstream
    raise RuntimeError("the map has no straight stretch long enough for a camera")


def neighbour_lane(waypoint: carla.Waypoint) -> carla.Waypoint:
    for other in (waypoint.get_left_lane(), waypoint.get_right_lane()):
        if other is None or other.lane_type != carla.LaneType.Driving:
            continue
        if other.lane_id * waypoint.lane_id > 0:
            return other
    return waypoint


def junction_ahead(stop: carla.Waypoint) -> int | None:
    current = stop
    for _ in range(round(JUNCTION_SEARCH_METERS / WALK_STEP_METERS)):
        if current.is_junction:
            return current.junction_id
        options = current.next(WALK_STEP_METERS)
        if not options:
            return None
        current = options[0]
    return None


def straight_upstream(stop: carla.Waypoint) -> float | None:
    for upstream in UPSTREAM_CHOICES_METERS:
        if is_straight(stop, lambda current: current.previous(WALK_STEP_METERS), upstream):
            return upstream
    return None


def neighbour_side(waypoint: carla.Waypoint) -> int:
    other = neighbour_lane(waypoint)
    if other is waypoint:
        return 0
    here, there = waypoint.transform.location, other.transform.location
    right = waypoint.transform.get_right_vector()
    return 1 if (there.x - here.x) * right.x + (there.y - here.y) * right.y > 0.0 else -1


def straightest(options: Sequence[carla.Waypoint], heading_degrees: float) -> carla.Waypoint:
    return min(options, key=lambda option: yaw_difference(option.transform.rotation.yaw, heading_degrees))


def try_to_hide_map_vehicles(world: carla.World) -> str:
    try:
        return f"{hide_map_vehicles(world)} map vehicles disabled"
    except RuntimeError as error:
        return f"the map vehicles could not be disabled: {error}"


def hide_map_vehicles(world: carla.World) -> int:
    world.unload_map_layer(carla.MapLayer.ParkedVehicles)
    labels = (
        carla.CityObjectLabel.Car,
        carla.CityObjectLabel.Truck,
        carla.CityObjectLabel.Bus,
        carla.CityObjectLabel.Train,
        carla.CityObjectLabel.Motorcycle,
        carla.CityObjectLabel.Bicycle,
    )
    identifiers = {found.id for label in labels for found in world.get_environment_objects(label)}
    world.enable_environment_objects(identifiers, False)
    return len(identifiers)


@dataclass(frozen=True, slots=True)
class Placement:
    actor: carla.Vehicle
    cargo: carla.Actor | None
    cargo_size: Vector | None

    def destroy(self) -> None:
        if self.cargo is not None:
            self.cargo.destroy()
        self.actor.destroy()


@dataclass(frozen=True, slots=True)
class Approach:
    stop: carla.Waypoint
    upstream_meters: float
    lights: tuple[carla.TrafficLight, ...]


@dataclass(frozen=True, slots=True)
class StopLine:
    light: carla.TrafficLight
    stop: carla.Waypoint
    junction_id: int


def shares_the_approach(line: StopLine, other: StopLine) -> bool:
    here, there = line.stop.transform, other.stop.transform
    return (
        other.junction_id == line.junction_id
        and yaw_difference(there.rotation.yaw, here.rotation.yaw) <= STRAIGHT_LIMIT_DEGREES
        and math.hypot(there.location.x - here.location.x, there.location.y - here.location.y) <= SAME_APPROACH_METERS
    )


class CarlaRecording:
    def __init__(
        self,
        world: carla.World,
        manager: carla.TrafficManager,
        plan: ScenarioPlan,
        view: View,
        hidden_map_vehicles: str,
    ) -> None:
        self._hidden_map_vehicles = hidden_map_vehicles
        definition = plan.definition
        self._world = world
        self._manager = manager
        self._plan = plan
        self._view = view
        self._ticks_per_frame = 1 if definition.usage == Usage.SHOWCASE else 2
        self.step_seconds = 1.0 / (definition.frames_per_second * self._ticks_per_frame)
        spots, self._upstream = straight_spots(world.get_map())
        self._spot_index = (plan.spot_choice + view.spot_offset) % len(spots)
        self._spot = spots[self._spot_index]
        self._spot_count = len(spots)
        self._camera_transform = self._place_camera()
        self.camera = CameraModel(FRAME_WIDTH, FRAME_HEIGHT, view.viewpoint.field_of_view_degrees)
        self._sensors: list[carla.Sensor] = []
        self._queues: list[queue.Queue[carla.Image]] = []
        self._placed: dict[str, Placement] = {}
        self._waiting = list(plan.vehicles)
        self._props: dict[str, PropBox] = {}
        self._history: list[dict[str, carla.Transform]] = []
        self._actor_ids: dict[str, int] = {}
        self._not_spawned: list[str] = []
        self._camera_attributes: dict[str, str] = {}
        self._sun: dict[str, float] = {}
        self._profile_applied = False
        self._portraits = 0
        self._target = next((item.identity for item in plan.vehicles if item.role == Role.TARGET), "")
        self._approaches: dict[tuple[int, Vector], Approach] = {}
        self._filmed_stop: StopPoint | None = None
        self._lights: tuple[carla.TrafficLight, ...] = ()
        self._cycle: LightCycle | None = None
        self._green: list[bool] = []
        self._green_since: float | None = -math.inf
        self._light_mismatches = 0
        self._seconds = -PRE_ROLL_SECONDS

    @property
    def details(self) -> Mapping[str, object]:
        transform = self._camera_transform
        return {
            "map": self._world.get_map().name,
            "spot_index": self._spot_index,
            "spot_count": self._spot_count,
            "upstream_meters": self._upstream,
            "camera_location": [round(value, 3) for value in vector_of(transform.location)],
            "camera_pitch_yaw": [round(transform.rotation.pitch, 3), round(transform.rotation.yaw, 3)],
            "profile_applied": self._profile_applied,
            "step_seconds": round(self.step_seconds, 6),
            "actor_ids": dict(self._actor_ids),
            "not_spawned": list(self._not_spawned),
            "hidden_map_vehicles": self._hidden_map_vehicles,
            "prop_boxes": {
                prop: {
                    "extent": [round(value, 3) for value in box.extent],
                    "location": [round(value, 3) for value in box.center],
                }
                for prop, box in self._props.items()
            },
            "camera_attributes": dict(self._camera_attributes),
            "sun": dict(self._sun),
            "approaches_found": len(self._approaches),
            "junction": self._junction_details(),
        }

    def _junction_details(self) -> Mapping[str, object] | None:
        if self._filmed_stop is None or self._cycle is None:
            return None
        return {
            "light_id": self._filmed_stop.light_id,
            "lights_controlled": len(self._lights),
            "junction_id": self._filmed_stop.junction_id,
            "stop_position": [round(value, 3) for value in self._filmed_stop.position],
            "target_stopped_at_red": self._cycle.stopped,
            "frames_on_red": self._green.count(False),
            "state_read_back_mismatches": self._light_mismatches,
        }

    @property
    def traffic(self) -> TrafficFailures:
        positions = [
            {identity: vector_of(transform.location) for identity, transform in frame.items()}
            for frame in self._history
        ]
        frames_per_second = self._plan.definition.frames_per_second
        if self._cycle is None:
            never_placed = [*self._not_spawned, *(vehicle.identity for vehicle in self._waiting)]
            return TrafficFailures(tuple(never_placed), stopped_vehicles(positions, frames_per_second))
        blocked = [
            vehicle.identity
            for vehicle in self._waiting
            if gives_up_on_the_entry(self._seconds, vehicle.entry_seconds, self._green_since)
        ]
        free = free_to_move(self._green, frames_per_second)
        return TrafficFailures(
            (*self._not_spawned, *blocked),
            stopped_vehicles(positions, frames_per_second, free),
            None if self._cycle.stopped else TARGET_NEVER_STOPPED,
        )

    def start(self) -> None:
        self._light_the_scene()
        library = self._world.get_blueprint_library()
        for name in SENSORS:
            blueprint = library.find(name)
            blueprint.set_attribute("image_size_x", str(FRAME_WIDTH))
            blueprint.set_attribute("image_size_y", str(FRAME_HEIGHT))
            blueprint.set_attribute("fov", str(self._view.viewpoint.field_of_view_degrees))
            if blueprint.has_attribute("post_process_profile"):
                blueprint.set_attribute("post_process_profile", self._view.profile)
                self._profile_applied = True
            sensor = self._world.spawn_actor(blueprint, self._camera_transform)
            assert isinstance(sensor, carla.Sensor)
            frames: queue.Queue[carla.Image] = queue.Queue()
            sensor.listen(frames.put)
            self._sensors.append(sensor)
            self._queues.append(frames)
        self._camera_attributes = dict(self._sensors[0].attributes)

    def _light_the_scene(self) -> None:
        sun = self._view.sun
        if sun is not None:
            weather = self._world.get_weather()
            weather.sun_altitude_angle = sun.altitude_degrees
            heading = self._camera_transform.rotation.yaw
            weather.sun_azimuth_angle = (heading + sun.degrees_from_camera_heading) % 360.0
            self._world.set_weather(weather)
        applied = self._world.get_weather()
        self._sun = {
            "altitude_degrees": round(applied.sun_altitude_angle, 2),
            "azimuth_degrees": round(applied.sun_azimuth_angle, 2),
        }

    def shots(self) -> Iterator[Shot]:
        definition = self._plan.definition
        pre_roll = round(PRE_ROLL_SECONDS / self.step_seconds)
        total = definition.duration_seconds * definition.frames_per_second * self._ticks_per_frame
        for tick in range(pre_roll + total):
            self._seconds = tick * self.step_seconds - PRE_ROLL_SECONDS
            self._remove_passed()
            self._spawn_due(self._seconds)
            self._run_the_light(self._seconds)
            frame = self._world.tick()
            recording_tick = tick - pre_roll
            if recording_tick >= 0 and recording_tick % self._ticks_per_frame == 0:
                yield self._shoot(frame)
            elif recording_tick < 0:
                self._drain()

    def alone(self, shot_index: int, identity: str) -> SensorFrame:
        transform = self._history[shot_index][identity]
        vehicle = next(item for item in self._plan.vehicles if item.identity == identity)
        self.clear_traffic()
        placed = self._create(vehicle, transform, ALONE_LIFT_METERS)
        if placed is None:
            raise RuntimeError(f"{identity} could not be placed alone")
        placed.actor.set_simulate_physics(False)
        placed.actor.set_transform(transform)
        self._placed[identity] = placed
        frame = 0
        for _ in range(ALONE_WARM_UP_TICKS):
            frame = self._world.tick()
        images = [self._image(frames, frame) for frames in self._queues]
        self.clear_traffic()
        return decode_sensors(bytes(images[1].raw_data), bytes(images[2].raw_data), FRAME_WIDTH, FRAME_HEIGHT)

    def portrait(self, model: str, rgb: tuple[int, int, int]) -> Shot:
        road = self._spot.previous(self._view.viewpoint.aim_distance_meters)[0].transform
        actor = self._spawn(model, rgb, road, ALONE_LIFT_METERS)
        if actor is None:
            raise RuntimeError(f"{model} could not be placed for its portrait")
        return self._still_shot("portrait", Placement(actor, None, None), road)

    def stop_points(self) -> list[StopPoint]:
        lines = self._stop_lines()
        points: list[StopPoint] = []
        for line in lines:
            side, upstream = neighbour_side(line.stop), straight_upstream(line.stop)
            if side == 0 or upstream is None or line.stop.is_junction:
                continue
            boxes = tuple(
                tuple(vector_of(vertex) for vertex in box.get_world_vertices(carla.Transform()))
                for box in line.light.get_light_boxes()
            )
            forward = line.stop.transform.get_forward_vector()
            position = vector_of(line.stop.transform.location)
            heading = (forward.x, forward.y, 0.0)
            points.append(StopPoint(line.light.id, line.junction_id, position, heading, boxes, side))
            lights = {other.light.id: other.light for other in lines if shares_the_approach(line, other)}
            self._approaches[(line.light.id, position)] = Approach(line.stop, upstream, tuple(lights.values()))
        return points

    def stage(self, stop: StopPoint, pose: CameraPose, vehicle: PlannedVehicle) -> Shot | None:
        approach = self._approaches[(stop.light_id, stop.position)]
        self._move_camera(pose)
        road = approach.stop.previous(-stopped_car_center_along())[0].transform
        placed = self._create(vehicle, road, ALONE_LIFT_METERS)
        return None if placed is None else self._still_shot(vehicle.identity, placed, road)

    def film_at(self, stop: StopPoint, pose: CameraPose) -> None:
        approach = self._approaches[(stop.light_id, stop.position)]
        self._move_camera(pose)
        self._spot, self._upstream = approach.stop, approach.upstream_meters
        self._filmed_stop, self._lights, self._cycle = stop, approach.lights, LightCycle()
        for light in self._traffic_lights():
            light.set_state(carla.TrafficLightState.Green)
        self._world.freeze_all_traffic_lights(True)

    def _traffic_lights(self) -> list[carla.TrafficLight]:
        lights: list[carla.TrafficLight] = []
        for actor in self._world.get_actors().filter(TRAFFIC_LIGHTS):
            assert isinstance(actor, carla.TrafficLight)
            lights.append(actor)
        return lights

    def _stop_lines(self) -> list[StopLine]:
        lines: list[StopLine] = []
        for light in self._traffic_lights():
            for stop in light.get_stop_waypoints():
                junction = junction_ahead(stop)
                if junction is not None:
                    lines.append(StopLine(light, stop, junction))
        return lines

    def _move_camera(self, pose: CameraPose) -> None:
        location = carla.Location(*pose.position)
        self._camera_transform = carla.Transform(location, carla.Rotation(pose.pitch_degrees, pose.yaw_degrees, 0.0))
        for sensor in self._sensors:
            sensor.set_transform(self._camera_transform)
        self._light_the_scene()

    def _still_shot(self, identity: str, placed: Placement, road: carla.Transform) -> Shot:
        try:
            placed.actor.set_simulate_physics(False)
            placed.actor.set_transform(road)
            ticks = PORTRAIT_SETTLE_TICKS if self._portraits == 0 else PORTRAIT_TICKS
            self._portraits += 1
            return self._shot_after(identity, placed, ticks)
        finally:
            placed.destroy()

    def _shot_after(self, identity: str, placed: Placement, ticks: int) -> Shot:
        images = self._advance(ticks)
        body = oriented_box(placed.actor, placed.actor.get_transform(), self._camera_transform)
        cargo = None if placed.cargo_size is None else box_on_roof(body, placed.cargo_size)
        sensors = decode_sensors(bytes(images[1].raw_data), bytes(images[2].raw_data), FRAME_WIDTH, FRAME_HEIGHT)
        return Shot(bytes(images[0].raw_data), sensors, (VehicleSolid(identity, body, cargo),))

    def _advance(self, ticks: int) -> list[carla.Image]:
        images: list[carla.Image] = []
        for _ in range(ticks):
            frame = self._world.tick()
            images = [self._image(frames, frame) for frames in self._queues]
        return images

    def try_cargo(self, vehicle: PlannedVehicle) -> CargoTrial | None:
        meters_before_the_spot = (
            self._view.viewpoint.aim_distance_meters if self._cycle is None else -stopped_car_center_along()
        )
        road = self._spot.previous(meters_before_the_spot)[0].transform
        placed = self._create(vehicle, road, SPAWN_LIFT_METERS)
        if placed is None:
            return None
        try:
            shot = self._shot_after(vehicle.identity, placed, round(CARGO_SETTLE_SECONDS / self.step_seconds))
            start = placed.actor.get_location()
            placed.actor.apply_control(carla.VehicleControl(throttle=CARGO_THROTTLE))
            self._advance(round(CARGO_DRIVE_SECONDS / self.step_seconds))
            end = placed.actor.get_location()
            return CargoTrial(shot, math.hypot(end.x - start.x, end.y - start.y))
        finally:
            placed.destroy()

    def _run_the_light(self, seconds: float) -> None:
        placed = self._placed.get(self._target)
        if self._cycle is None or placed is None:
            return
        line, location = self._spot.transform, placed.actor.get_location()
        forward = line.get_forward_vector()
        distance = (line.location.x - location.x) * forward.x + (line.location.y - location.y) * forward.y
        velocity = placed.actor.get_velocity()
        red = self._cycle.step(seconds, distance, math.hypot(velocity.x, velocity.y)) is LightPhase.HOLDING
        if red != (self._green_since is None):
            self._green_since = None if red else seconds
            for light in self._lights:
                light.set_state(carla.TrafficLightState.Red if red else carla.TrafficLightState.Green)

    def clear_traffic(self) -> None:
        for identity in list(self._placed):
            self._remove(identity)

    def destroy(self) -> None:
        self.clear_traffic()
        for sensor in self._sensors:
            sensor.stop()
            sensor.destroy()
        self._sensors = []

    def _place_camera(self) -> carla.Transform:
        viewpoint = self._view.viewpoint
        road = self._spot.transform
        forward, right = road.get_forward_vector(), road.get_right_vector()
        origin = carla.Location(
            road.location.x + right.x * viewpoint.lateral_meters,
            road.location.y + right.y * viewpoint.lateral_meters,
            road.location.z + viewpoint.height_meters,
        )
        aim = carla.Location(
            road.location.x - forward.x * viewpoint.aim_distance_meters,
            road.location.y - forward.y * viewpoint.aim_distance_meters,
            road.location.z + AIM_HEIGHT_METERS,
        )
        dx, dy, dz = aim.x - origin.x, aim.y - origin.y, aim.z - origin.z
        pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
        return carla.Transform(origin, carla.Rotation(pitch, math.degrees(math.atan2(dy, dx)), 0.0))

    def _entry(self, lane: int) -> carla.Waypoint:
        start = self._spot.previous(self._upstream - ENTRY_MARGIN_METERS)[0]
        return neighbour_lane(start) if lane else start

    def _spawn_due(self, seconds: float) -> None:
        while self._waiting and self._waiting[0].entry_seconds <= seconds:
            vehicle = self._waiting[0]
            entry = self._entry(vehicle.lane)
            placed = self._create(vehicle, entry.transform, SPAWN_LIFT_METERS)
            if placed is None:
                if not gives_up_on_the_entry(seconds, vehicle.entry_seconds, self._green_since):
                    return
                self._not_spawned.append(vehicle.identity)
            else:
                self._placed[vehicle.identity] = placed
                self._actor_ids[vehicle.identity] = placed.actor.id
                self._drive(placed.actor, entry)
            self._waiting.pop(0)

    def _spawn(
        self, model: str, rgb: tuple[int, int, int] | None, transform: carla.Transform, lift: float
    ) -> carla.Vehicle | None:
        blueprint = self._world.get_blueprint_library().find(model)
        if rgb is not None and blueprint.has_attribute("color"):
            blueprint.set_attribute("color", ",".join(str(level) for level in rgb))
        location = carla.Location(transform.location.x, transform.location.y, transform.location.z + lift)
        actor = self._world.try_spawn_actor(blueprint, carla.Transform(location, transform.rotation))
        if actor is None:
            return None
        assert isinstance(actor, carla.Vehicle)
        require_volume(actor, model)
        return actor

    def _create(self, vehicle: PlannedVehicle, transform: carla.Transform, lift: float) -> Placement | None:
        paint = None if vehicle.color is None else PAINTS[vehicle.color]
        actor = self._spawn(vehicle.model, paint, transform, lift)
        if actor is None:
            return None
        if vehicle.cargo is None:
            return Placement(actor, None, None)
        return Placement(actor, *self._load(actor, vehicle.cargo))

    def _drive(self, actor: carla.Vehicle, entry: carla.Waypoint) -> None:
        path: list[carla.Location] = []
        current = entry
        for _ in range(PATH_POINTS):
            options = current.next(PATH_STEP_METERS)
            if not options:
                break
            current = options[0] if self._cycle is None else straightest(options, current.transform.rotation.yaw)
            path.append(current.transform.location)
        actor.set_autopilot(True, self._manager.get_port())
        self._manager.set_path(actor, path)
        self._manager.auto_lane_change(actor, False)
        self._manager.ignore_lights_percentage(actor, 100.0 if self._cycle is None else 0.0)
        self._manager.ignore_signs_percentage(actor, 100.0)
        self._manager.distance_to_leading_vehicle(actor, FOLLOWING_DISTANCE_METERS)
        self._manager.set_desired_speed(actor, SPEED_KILOMETERS_PER_HOUR)
        self._manager.update_vehicle_lights(actor, True)

    def _cargo_rotation(self, prop: str) -> carla.Rotation:
        if not lies_flat(prop, self._plan.definition.usage):
            return carla.Rotation()
        pitch, yaw, roll = LYING_ROTATION
        return carla.Rotation(pitch, yaw, roll)

    def _prop_box(self, prop: str) -> PropBox:
        if prop not in self._props:
            road = self._spot.transform.location
            above = carla.Transform(carla.Location(road.x, road.y, road.z + MEASURE_HEIGHT_METERS))
            actor = self._world.spawn_actor(self._world.get_blueprint_library().find(prop), above)
            try:
                require_volume(actor, prop)
                extent, location = actor.bounding_box.extent, actor.bounding_box.location
                self._props[prop] = PropBox((extent.x, extent.y, extent.z), vector_of(location))
            finally:
                actor.destroy()
        return self._props[prop]

    def _load(self, vehicle: carla.Vehicle, prop: str) -> tuple[carla.Actor, Vector]:
        rotation = self._cargo_rotation(prop)
        matrix = carla.Transform(carla.Location(), rotation).get_matrix()
        load = roof_load(self._prop_box(prop), [row[:3] for row in matrix[:3]])
        box = vehicle.bounding_box
        forward, right, up = load.attach
        relative = carla.Transform(
            carla.Location(box.location.x + forward, box.location.y + right, box.location.z + box.extent.z + up),
            rotation,
        )
        blueprint = self._world.get_blueprint_library().find(prop)
        cargo = self._world.spawn_actor(
            blueprint, relative, attach_to=vehicle, attachment_type=carla.AttachmentType.Rigid
        )
        cargo.set_collisions(False)
        return cargo, load.size

    def _remove_passed(self) -> None:
        road = self._spot.transform
        forward = road.get_forward_vector()
        exit_meters = EXIT_METERS if self._cycle is None else JUNCTION_EXIT_METERS
        for identity, placed in list(self._placed.items()):
            location = placed.actor.get_location()
            passed = (location.x - road.location.x) * forward.x + (location.y - road.location.y) * forward.y
            if passed > exit_meters:
                self._remove(identity)

    def _remove(self, identity: str) -> None:
        self._placed.pop(identity).destroy()

    def _image(self, frames: "queue.Queue[carla.Image]", frame: int) -> carla.Image:
        image = frames.get(timeout=FRAME_WAIT_SECONDS)
        while image.frame < frame:
            image = frames.get(timeout=FRAME_WAIT_SECONDS)
        return image

    def _drain(self) -> None:
        for frames in self._queues:
            while not frames.empty():
                frames.get_nowait()

    def _shoot(self, frame: int) -> Shot:
        images = [self._image(frames, frame) for frames in self._queues]
        if self._cycle is not None:
            green = self._green_since is not None
            expected = carla.TrafficLightState.Green if green else carla.TrafficLightState.Red
            self._light_mismatches += any(light.get_state() != expected for light in self._lights)
            self._green.append(green)
        solids: list[VehicleSolid] = []
        transforms: dict[str, carla.Transform] = {}
        for identity, placed in self._placed.items():
            transform = placed.actor.get_transform()
            transforms[identity] = transform
            body = oriented_box(placed.actor, transform, self._camera_transform)
            cargo = None if placed.cargo_size is None else box_on_roof(body, placed.cargo_size)
            solids.append(VehicleSolid(identity, body, cargo))
        self._history.append(transforms)
        sensors = decode_sensors(bytes(images[1].raw_data), bytes(images[2].raw_data), FRAME_WIDTH, FRAME_HEIGHT)
        return Shot(bytes(images[0].raw_data), sensors, tuple(solids))


class CarlaScenarioSimulator:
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

    def versions(self) -> Mapping[str, str]:
        return {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "carla_client": self._client.get_client_version(),
            "carla_server": self._client.get_server_version(),
        }

    @contextmanager
    def record(self, plan: ScenarioPlan, view: View) -> Generator[CarlaRecording]:
        definition = plan.definition
        original = self._client.get_world().get_settings()
        settings = self._client.get_world().get_settings()
        settings.synchronous_mode = True
        ticks_per_frame = 1 if definition.usage == Usage.SHOWCASE else 2
        settings.fixed_delta_seconds = (
            1.0 / definition.frames_per_second if ticks_per_frame == 1 else MEASURED_STEP_SECONDS
        )
        settings.deterministic_collisions = True
        self._client.get_world().apply_settings(settings)
        world = self._client.reload_world(False)
        manager = self._client.get_trafficmanager(TRAFFIC_MANAGER_PORT)
        manager.set_synchronous_mode(True)
        manager.set_random_device_seed(definition.seed)
        world.set_weather(getattr(carla.WeatherParameters, WEATHERS[definition.weather]))
        recording = CarlaRecording(world, manager, plan, view, try_to_hide_map_vehicles(world))
        try:
            recording.start()
            yield recording
        finally:
            recording.destroy()
            manager.set_synchronous_mode(False)
            world.apply_settings(original)
