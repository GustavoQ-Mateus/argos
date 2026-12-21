import math
import queue
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import carla

from argos.evaluation.adapters.carla_world import Photographer, four_wheel_models, look_at, progress, synchronous
from argos.evaluation.probe.attempts import AttemptGuard
from argos.evaluation.probe.crops import Crop
from argos.evaluation.probe.geometry import PixelBox, padded, project_box, to_camera_frame
from argos.evaluation.probe.png import changed_share, crop_to_rgb, encode_png
from argos.evaluation.probe.ports import RoofCapture
from argos.evaluation.probe.props import choose_prop
from argos.evaluation.probe.scene import is_stable_scene

FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080
FIELD_OF_VIEW = 90.0
CAMERA_HEIGHT_METERS = 4.0
START_DISTANCE_METERS = 9.0
CLOSEST_DISTANCE_METERS = 4.0
DISTANCE_SHRINK = 0.8
TARGET_VEHICLE_WIDTH_PX = 140
AZIMUTHS_DEGREES = (35.0, 105.0, 175.0, 245.0, 315.0)
SPAWN_STRIDE = 7
ATTEMPTS_PER_PAIR = 3
MAX_CONSECUTIVE_FAILURES = 5
TIME_BUDGET_SECONDS = 15 * 60
CLEARANCE_ABOVE_ROOF_METERS = 0.3
ROOF_CORNER_TOLERANCE_METERS = 0.05
TOP_PADDING_RATIO = 0.35
SIDE_PADDING_RATIO = 0.10
SPAWN_LIFT_METERS = 0.3
MEASURE_LIFT_METERS = 30.0
SETTLING_SHOTS = 2
MINIMUM_PROP_HEIGHT_METERS = 0.2
ATTACHMENT = "attach_to the vehicle, AttachmentType.Rigid, resting on the top of the vehicle bounding box"


@dataclass(frozen=True, slots=True)
class PropGeometry:
    width: float
    length: float
    height: float
    base_offset: float


@dataclass
class CaptureState:
    prop: str
    geometry: PropGeometry
    distance: float = 0.0
    visible_shares: list[float] | None = None


def measure_prop(world: carla.World, prop: str, spawn_point: carla.Transform) -> PropGeometry:
    blueprint = world.get_blueprint_library().find(prop)
    above = carla.Transform(
        carla.Location(spawn_point.location.x, spawn_point.location.y, spawn_point.location.z + MEASURE_LIFT_METERS)
    )
    actor = world.spawn_actor(blueprint, above)
    try:
        box = actor.bounding_box
        return PropGeometry(box.extent.y * 2.0, box.extent.x * 2.0, box.extent.z * 2.0, box.location.z - box.extent.z)
    finally:
        actor.destroy()


def measure_props(world: carla.World, props: Sequence[str], spawn_point: carla.Transform) -> dict[str, PropGeometry]:
    measured: dict[str, PropGeometry] = {}
    for prop in props:
        try:
            measured[prop] = measure_prop(world, prop, spawn_point)
        except RuntimeError as error:
            progress(f"prop {prop} could not be measured: {error}")
            continue
        geometry = measured[prop]
        progress(f"prop {prop} measured {geometry.width:.2f} x {geometry.length:.2f} x {geometry.height:.2f} m")
    return measured


def capture_roof_pairs(world: carla.World, pairs: int, folder: Path, props: Sequence[str]) -> RoofCapture:
    folder.mkdir(parents=True, exist_ok=True)
    models = [
        model for model in four_wheel_models(world) if world.get_blueprint_library().find(model).has_attribute("color")
    ]
    spawn_points = world.get_map().get_spawn_points()
    crops: list[Crop] = []
    skipped: list[str] = []
    geometries = measure_props(world, props, spawn_points[0])
    prop = choose_prop(
        {name: geometry.height for name, geometry in geometries.items()}, props, MINIMUM_PROP_HEIGHT_METERS
    )
    progress(f"prop {prop} chosen")
    state = CaptureState(prop, geometries[prop])
    visible_shares: list[float] = []
    guard = AttemptGuard(MAX_CONSECUTIVE_FAILURES, TIME_BUDGET_SECONDS)
    with synchronous(world), Photographer(world, FRAME_WIDTH, FRAME_HEIGHT, FIELD_OF_VIEW) as photographer:
        for attempt in range(pairs * ATTEMPTS_PER_PAIR):
            if len(crops) == pairs * 2:
                break
            reason = guard.stop_reason()
            if reason is not None:
                skipped.append(reason)
                progress(reason)
                break
            model = models[attempt % len(models)]
            start = spawn_points[(attempt * SPAWN_STRIDE) % len(spawn_points)]
            progress(f"attempt {attempt} {model} started")
            try:
                pair = photograph_pair(world, photographer, model, start, attempt, folder, state)
            except (RuntimeError, queue.Empty) as error:
                guard.record(False)
                skipped.append(f"{model}: {type(error).__name__} {error}")
                progress(f"attempt {attempt} failed: {type(error).__name__} {error}")
                continue
            if pair is None:
                skipped.append(f"{model}: no clear view where the vehicle fits the frame at the target width")
                progress(f"attempt {attempt} skipped: no clear view")
                continue
            guard.record(True)
            crops.extend(pair.crops)
            visible_shares.append(pair.visible_share)
            progress(f"attempt {attempt} done, {len(crops)} crops, box visible share {pair.visible_share:.2f}")
    sizes = {name: (item.width, item.length, item.height) for name, item in geometries.items()}
    return RoofCapture(prop, ATTACHMENT, state.geometry.height, sizes, state.distance, crops, visible_shares, skipped)


@dataclass(frozen=True, slots=True)
class Pair:
    crops: list[Crop]
    visible_share: float


def photograph_pair(
    world: carla.World,
    photographer: Photographer,
    model: str,
    start: carla.Transform,
    attempt: int,
    folder: Path,
    state: CaptureState,
) -> Pair | None:
    blueprint = world.get_blueprint_library().find(model)
    colors = blueprint.get_attribute("color").recommended_values
    blueprint.set_attribute("color", colors[attempt % len(colors)])
    placement = carla.Transform(
        carla.Location(start.location.x, start.location.y, start.location.z + SPAWN_LIFT_METERS), start.rotation
    )
    vehicle = world.spawn_actor(blueprint, placement)
    try:
        vehicle.set_simulate_physics(False)
        vertices = vehicle.bounding_box.get_world_vertices(placement)
        roof = carla.Location(placement.location.x, placement.location.y, vertices_top(vertices))
        view = find_view(world, photographer, placement, vertices, roof, attempt)
        if view is None:
            return None
        camera, region, width, distance = view
        state.distance = distance
        progress(f"attempt {attempt} view found at {distance:.1f} m")
        for _ in range(SETTLING_SHOTS):
            photographer.shoot(camera)
        empty = photographer.shoot(camera)
        write_crop(empty, region, folder / f"empty-{attempt}.png")
        repeated = photographer.shoot(camera)
        if not is_stable_scene(crop_pixels(empty, region), crop_pixels(repeated, region)):
            raise RuntimeError("the scene changed between two shots before the prop was attached")
        attached = attach_prop(world, vehicle, state)
        try:
            progress(f"attempt {attempt} prop attached, height {state.geometry.height:.2f} m")
            loaded = photographer.shoot(camera)
            write_crop(loaded, region, folder / f"box-{attempt}.png")
            footprint = prop_footprint(camera, attached, photographer)
        finally:
            attached.destroy()
        share = visible_share(empty, repeated, loaded, footprint, photographer.width)
        crops = [Crop(f"empty-{attempt}.png", False, width), Crop(f"box-{attempt}.png", True, width)]
        return Pair(crops, share)
    finally:
        vehicle.destroy()


def vertices_top(vertices: list[carla.Location]) -> float:
    return max(vertex.z for vertex in vertices)


def find_view(
    world: carla.World,
    photographer: Photographer,
    placement: carla.Transform,
    vertices: list[carla.Location],
    roof: carla.Location,
    attempt: int,
) -> tuple[carla.Transform, PixelBox, int, float] | None:
    targets = roof_targets(vertices, roof)
    for turn in range(len(AZIMUTHS_DEGREES)):
        azimuth = math.radians(AZIMUTHS_DEGREES[(attempt + turn) % len(AZIMUTHS_DEGREES)] + placement.rotation.yaw)
        distance = START_DISTANCE_METERS
        while distance >= CLOSEST_DISTANCE_METERS:
            origin = carla.Location(
                roof.x + distance * math.cos(azimuth),
                roof.y + distance * math.sin(azimuth),
                roof.z + CAMERA_HEIGHT_METERS,
            )
            camera = carla.Transform(origin, look_at(origin, roof))
            matrix = camera.get_inverse_matrix()
            points = [to_camera_frame(matrix, (vertex.x, vertex.y, vertex.z)) for vertex in vertices]
            box = project_box(points, photographer.field_of_view, photographer.width, photographer.height)
            if box is not None and box.width >= TARGET_VEHICLE_WIDTH_PX and is_clear(world, origin, targets):
                region = padded(box, TOP_PADDING_RATIO, SIDE_PADDING_RATIO, photographer.width, photographer.height)
                return camera, region, box.width, distance
            distance *= DISTANCE_SHRINK
    return None


def roof_targets(vertices: list[carla.Location], roof: carla.Location) -> list[carla.Location]:
    top = vertices_top(vertices)
    corners = [vertex for vertex in vertices if vertex.z >= top - ROOF_CORNER_TOLERANCE_METERS]
    points = [*corners, roof]
    return [carla.Location(point.x, point.y, top + CLEARANCE_ABOVE_ROOF_METERS) for point in points]


def is_clear(world: carla.World, origin: carla.Location, targets: list[carla.Location]) -> bool:
    return all(not world.cast_ray(origin, target) for target in targets)


def attach_prop(world: carla.World, vehicle: carla.Actor, state: CaptureState) -> carla.Actor:
    box = vehicle.bounding_box
    roof_top = box.location.z + box.extent.z
    blueprint = world.get_blueprint_library().find(state.prop)
    relative = carla.Transform(carla.Location(box.location.x, box.location.y, roof_top - state.geometry.base_offset))
    return world.spawn_actor(blueprint, relative, attach_to=vehicle, attachment_type=carla.AttachmentType.Rigid)


def prop_footprint(camera: carla.Transform, attached: carla.Actor, photographer: Photographer) -> PixelBox | None:
    vertices = attached.bounding_box.get_world_vertices(attached.get_transform())
    matrix = camera.get_inverse_matrix()
    points = [to_camera_frame(matrix, (vertex.x, vertex.y, vertex.z)) for vertex in vertices]
    box = project_box(points, photographer.field_of_view, photographer.width, photographer.height)
    if box is None:
        return None
    clipped = PixelBox(
        max(0, box.left), max(0, box.top), min(photographer.width, box.right), min(photographer.height, box.bottom)
    )
    return clipped if clipped.width > 0 and clipped.height > 0 else None


def visible_share(
    empty: carla.Image, repeated: carla.Image, loaded: carla.Image, footprint: PixelBox | None, frame_width: int
) -> float:
    if footprint is None:
        return 0.0
    before = crop_to_rgb(bytes(empty.raw_data), frame_width, footprint)
    noise = changed_share(before, crop_to_rgb(bytes(repeated.raw_data), frame_width, footprint))
    shown = changed_share(before, crop_to_rgb(bytes(loaded.raw_data), frame_width, footprint))
    return max(0.0, shown - noise)


def crop_pixels(image: carla.Image, region: PixelBox) -> bytes:
    return crop_to_rgb(bytes(image.raw_data), image.width, region)


def write_crop(image: carla.Image, region: PixelBox, destination: Path) -> None:
    rgb = crop_to_rgb(bytes(image.raw_data), image.width, region)
    destination.write_bytes(encode_png(rgb, region.width, region.height))
