import math
from collections.abc import Sequence
from pathlib import Path

import carla

from argos.evaluation.adapters.carla_world import Photographer, look_at, synchronous
from argos.evaluation.probe.appearance import matching_names
from argos.evaluation.probe.geometry import PixelBox, project_box, to_camera_frame
from argos.evaluation.probe.png import changed_share, crop_to_rgb
from argos.evaluation.probe.ports import AppearanceTrial

CLOSE_UP_WIDTH = 1280
CLOSE_UP_HEIGHT = 720
CLOSE_UP_FIELD_OF_VIEW = 70.0
CLOSE_UP_DISTANCE_METERS = 6.0
CLOSE_UP_HEIGHT_METERS = 1.6
REAR_AZIMUTH_DEGREES = 200.0
PLATE_DISTANCE_METERS = 2.4
PLATE_HEIGHT_METERS = 0.7
PLATE_FIELD_OF_VIEW = 60.0
TEXTURE_SIZE = 64
TEST_COLOR = (255, 0, 255, 255)
SPAWN_LIFT_METERS = 0.3
BODY_ITEM = "body"
GENERIC_MECHANISM = "actor.apply_texture"
BY_NAME_MECHANISM = "world.apply_color_texture_to_object"
NO_MATCH = "no object, component, bone or socket name matches this item"


def trial_appearance(world: carla.World, model: str, items: Sequence[str], folder: Path) -> list[AppearanceTrial]:
    folder.mkdir(parents=True, exist_ok=True)
    trials: list[AppearanceTrial] = []
    with synchronous(world), Photographer(world, CLOSE_UP_WIDTH, CLOSE_UP_HEIGHT, CLOSE_UP_FIELD_OF_VIEW) as camera:
        for item in (BODY_ITEM, *items):
            trials.append(trial(world, camera, model, item, folder))
    return trials


def part_names(vehicle: carla.Actor) -> list[str]:
    names: list[str] = []
    for lister in (vehicle.get_component_names, vehicle.get_bone_names, vehicle.get_socket_names):
        try:
            names.extend(lister())
        except RuntimeError:
            continue
    return sorted(set(names))


def trial(world: carla.World, camera: Photographer, model: str, item: str, folder: Path) -> AppearanceTrial:
    placement = start_point(world)
    before_names = set(world.get_names_of_all_objects())
    vehicle = world.spawn_actor(world.get_blueprint_library().find(model), placement)
    try:
        vehicle.set_simulate_physics(False)
        world.tick()
        added = sorted(set(world.get_names_of_all_objects()) - before_names)
        parts = part_names(vehicle)
        found = [] if item == BODY_ITEM else matching_names(item, [*added, *parts])
        if item != BODY_ITEM and not found:
            return AppearanceTrial(model, item, [], "none", None, NO_MATCH)
        view = rear_view(vehicle, placement)
        before = camera.shoot(view[0])
        mechanism, error = apply_test_texture(world, vehicle, found)
        after = camera.shoot(view[0])
        share = measure_change(before, after, view[1])
        safe = model.replace(".", "-")
        save(before, folder / f"{safe}-{item}-before.png")
        save(after, folder / f"{safe}-{item}-after.png")
        return AppearanceTrial(model, item, found, mechanism, share, error, parts if item == BODY_ITEM else ())
    finally:
        vehicle.destroy()


def apply_test_texture(world: carla.World, vehicle: carla.Actor, found: list[str]) -> tuple[str, str | None]:
    texture = carla.TextureColor(TEXTURE_SIZE, TEXTURE_SIZE)
    color = carla.Color(*TEST_COLOR)
    for x in range(TEXTURE_SIZE):
        for y in range(TEXTURE_SIZE):
            texture.set(x, y, color)
    mechanism = BY_NAME_MECHANISM if found else GENERIC_MECHANISM
    try:
        if not found:
            vehicle.apply_texture(carla.MaterialParameter.Diffuse, texture)
        for name in found:
            world.apply_color_texture_to_object(name, carla.MaterialParameter.Diffuse, texture)
    except RuntimeError as error:
        return mechanism, f"{type(error).__name__}: {error}"
    return mechanism, None


def start_point(world: carla.World) -> carla.Transform:
    start = world.get_map().get_spawn_points()[0]
    return carla.Transform(
        carla.Location(start.location.x, start.location.y, start.location.z + SPAWN_LIFT_METERS), start.rotation
    )


def rear_view(vehicle: carla.Actor, placement: carla.Transform) -> tuple[carla.Transform, PixelBox]:
    azimuth = math.radians(REAR_AZIMUTH_DEGREES + placement.rotation.yaw)
    center = carla.Location(placement.location.x, placement.location.y, placement.location.z + 0.8)
    origin = carla.Location(
        center.x + CLOSE_UP_DISTANCE_METERS * math.cos(azimuth),
        center.y + CLOSE_UP_DISTANCE_METERS * math.sin(azimuth),
        center.z + CLOSE_UP_HEIGHT_METERS,
    )
    view = carla.Transform(origin, look_at(origin, center))
    vertices = vehicle.bounding_box.get_world_vertices(placement)
    points = [to_camera_frame(view.get_inverse_matrix(), (vertex.x, vertex.y, vertex.z)) for vertex in vertices]
    box = project_box(points, CLOSE_UP_FIELD_OF_VIEW, CLOSE_UP_WIDTH, CLOSE_UP_HEIGHT)
    return view, clamp(box)


def clamp(box: PixelBox | None) -> PixelBox:
    if box is None:
        return PixelBox(0, 0, CLOSE_UP_WIDTH, CLOSE_UP_HEIGHT)
    return PixelBox(max(0, box.left), max(0, box.top), min(CLOSE_UP_WIDTH, box.right), min(CLOSE_UP_HEIGHT, box.bottom))


def measure_change(before: carla.Image, after: carla.Image, region: PixelBox) -> float | None:
    if region.width <= 0 or region.height <= 0:
        return None
    first = crop_to_rgb(bytes(before.raw_data), before.width, region)
    second = crop_to_rgb(bytes(after.raw_data), after.width, region)
    return changed_share(first, second)


def save(image: carla.Image, destination: Path) -> None:
    image.save_to_disk(str(destination))


def capture_plate_views(world: carla.World, model: str, folder: Path) -> list[str]:
    folder.mkdir(parents=True, exist_ok=True)
    placement = start_point(world)
    names: list[str] = []
    with synchronous(world), Photographer(world, CLOSE_UP_WIDTH, CLOSE_UP_HEIGHT, PLATE_FIELD_OF_VIEW) as camera:
        vehicle = world.spawn_actor(world.get_blueprint_library().find(model), placement)
        try:
            vehicle.set_simulate_physics(False)
            box = vehicle.bounding_box
            for label, sign in (("rear", -1.0), ("front", 1.0)):
                yaw = math.radians(placement.rotation.yaw)
                reach = sign * (box.extent.x + PLATE_DISTANCE_METERS)
                target_reach = sign * box.extent.x
                bottom = placement.location.z + box.location.z - box.extent.z
                origin = carla.Location(
                    placement.location.x + reach * math.cos(yaw),
                    placement.location.y + reach * math.sin(yaw),
                    bottom + PLATE_HEIGHT_METERS,
                )
                target = carla.Location(
                    placement.location.x + target_reach * math.cos(yaw),
                    placement.location.y + target_reach * math.sin(yaw),
                    bottom + PLATE_HEIGHT_METERS,
                )
                image = camera.shoot(carla.Transform(origin, look_at(origin, target)))
                name = f"{model.replace('.', '-')}-{label}.png"
                save(image, folder / name)
                names.append(name)
        finally:
            vehicle.destroy()
    return names
