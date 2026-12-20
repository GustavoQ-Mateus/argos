import math
from pathlib import Path

import carla

from argos.evaluation.adapters.carla_world import Photographer, four_wheel_models, look_at, synchronous
from argos.evaluation.probe.crops import Crop
from argos.evaluation.probe.geometry import PixelBox, padded, project_box, to_camera_frame
from argos.evaluation.probe.png import crop_to_rgb, encode_png
from argos.evaluation.probe.ports import RoofCapture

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
TOP_PADDING_RATIO = 0.35
SIDE_PADDING_RATIO = 0.10
SPAWN_LIFT_METERS = 0.3
ATTACHMENT = "attach_to the vehicle, AttachmentType.Rigid, resting on the top of the vehicle bounding box"


def capture_roof_pairs(world: carla.World, pairs: int, folder: Path, prop: str) -> RoofCapture:
    folder.mkdir(parents=True, exist_ok=True)
    models = [
        model for model in four_wheel_models(world) if world.get_blueprint_library().find(model).has_attribute("color")
    ]
    spawn_points = world.get_map().get_spawn_points()
    crops: list[Crop] = []
    skipped: list[str] = []
    state = {"prop_height": 0.0, "distance": 0.0}
    with synchronous(world), Photographer(world, FRAME_WIDTH, FRAME_HEIGHT, FIELD_OF_VIEW) as photographer:
        for attempt in range(pairs * ATTEMPTS_PER_PAIR):
            if len(crops) == pairs * 2:
                break
            model = models[attempt % len(models)]
            start = spawn_points[(attempt * SPAWN_STRIDE) % len(spawn_points)]
            try:
                pair = photograph_pair(world, photographer, model, start, attempt, folder, prop, state)
            except RuntimeError as error:
                skipped.append(f"{model}: {error}")
                continue
            if pair is None:
                skipped.append(f"{model}: the vehicle did not fit the frame at the target width")
                continue
            crops.extend(pair)
    return RoofCapture(prop, ATTACHMENT, state["prop_height"], state["distance"], crops, skipped)


def photograph_pair(
    world: carla.World,
    photographer: Photographer,
    model: str,
    start: carla.Transform,
    attempt: int,
    folder: Path,
    prop: str,
    state: dict[str, float],
) -> list[Crop] | None:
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
        view = find_view(photographer, placement, vertices, roof, attempt)
        if view is None:
            return None
        camera, region, width, distance = view
        state["distance"] = distance
        empty = photographer.shoot(camera)
        write_crop(empty, region, folder / f"empty-{attempt}.png")
        attached = attach_prop(world, vehicle, prop)
        try:
            state["prop_height"] = attached.bounding_box.extent.z * 2.0
            loaded = photographer.shoot(camera)
            write_crop(loaded, region, folder / f"box-{attempt}.png")
        finally:
            attached.destroy()
        return [Crop(f"empty-{attempt}.png", False, width), Crop(f"box-{attempt}.png", True, width)]
    finally:
        vehicle.destroy()


def vertices_top(vertices: list[carla.Location]) -> float:
    return max(vertex.z for vertex in vertices)


def find_view(
    photographer: Photographer,
    placement: carla.Transform,
    vertices: list[carla.Location],
    roof: carla.Location,
    attempt: int,
) -> tuple[carla.Transform, PixelBox, int, float] | None:
    azimuth = math.radians(AZIMUTHS_DEGREES[attempt % len(AZIMUTHS_DEGREES)] + placement.rotation.yaw)
    distance = START_DISTANCE_METERS
    while distance >= CLOSEST_DISTANCE_METERS:
        origin = carla.Location(
            roof.x + distance * math.cos(azimuth), roof.y + distance * math.sin(azimuth), roof.z + CAMERA_HEIGHT_METERS
        )
        camera = carla.Transform(origin, look_at(origin, roof))
        matrix = camera.get_inverse_matrix()
        points = [to_camera_frame(matrix, (vertex.x, vertex.y, vertex.z)) for vertex in vertices]
        box = project_box(points, photographer.field_of_view, photographer.width, photographer.height)
        if box is not None and box.width >= TARGET_VEHICLE_WIDTH_PX:
            region = padded(box, TOP_PADDING_RATIO, SIDE_PADDING_RATIO, photographer.width, photographer.height)
            return camera, region, box.width, distance
        distance *= DISTANCE_SHRINK
    return None


def attach_prop(world: carla.World, vehicle: carla.Actor, prop: str) -> carla.Actor:
    box = vehicle.bounding_box
    roof_top = box.location.z + box.extent.z
    blueprint = world.get_blueprint_library().find(prop)
    attached = world.spawn_actor(
        blueprint,
        carla.Transform(carla.Location(box.location.x, 0.0, roof_top)),
        attach_to=vehicle,
        attachment_type=carla.AttachmentType.Rigid,
    )
    prop_box = attached.bounding_box
    base = prop_box.location.z - prop_box.extent.z
    attached.set_transform(carla.Transform(carla.Location(box.location.x, 0.0, roof_top - base)))
    return attached


def write_crop(image: carla.Image, region: PixelBox, destination: Path) -> None:
    rgb = crop_to_rgb(bytes(image.raw_data), image.width, region)
    destination.write_bytes(encode_png(rgb, region.width, region.height))
