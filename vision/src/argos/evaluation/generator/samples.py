import math
import time
import traceback
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from argos.evaluation.domain.acceptance import (
    MINIMUM_CARGO_PIXELS,
    MINIMUM_WIDTH_PIXELS,
    cargo_placement,
    is_countable,
    misplacement,
)
from argos.evaluation.domain.framing import MINIMUM_UNOBSTRUCTED_SHARE, fits_the_frame
from argos.evaluation.domain.ground_truth import (
    CameraModel,
    CargoFit,
    VehicleAnnotation,
    VehicleSolid,
    observe,
)
from argos.evaluation.domain.junction import MINIMUM_TARGET_WIDTH_SHARE, CameraPose, clear_the_lane
from argos.evaluation.domain.planner import Role, ScenarioPlan, plan_scenario
from argos.evaluation.domain.png import encode_png
from argos.evaluation.domain.scenario import SHOWCASE_FRAMES_PER_SECOND, ScenarioDefinition, Usage
from argos.evaluation.domain.views import SampleVariant
from argos.evaluation.generator.junction import (
    MINIMUM_LIGHT_PIXELS,
    NO_JUNCTION,
    KeepScout,
    frame_the_junction,
    light_pixels,
)
from argos.evaluation.generator.ports import Recording, Shot, Simulator
from argos.evaluation.generator.records import annotation_document, save_sensors, write_json

SAMPLE_DURATION_SECONDS = 40
FRAMES_AFTER_THE_TARGET_LEFT = SHOWCASE_FRAMES_PER_SECOND
STILL_BETWEEN_FRAMES_METERS = 0.02
SCOUTING_FOLDER = "scouting"
NEVER_WHOLE = "the target is never whole and unobstructed in the picture"
NEVER_AT_THE_LIGHT = "the target never stood at the light, whole, close and unobstructed"


@dataclass(frozen=True)
class Sighting:
    index: int
    annotation: VehicleAnnotation
    unclaimed_pixels: int


def samples_folder(results: Path) -> Path:
    return results / "samples"


def sample_plan(variant: SampleVariant) -> ScenarioPlan:
    definition = ScenarioDefinition(
        f"sample{variant.name}",
        Usage.SHOWCASE,
        variant.seed,
        variant.weather,
        SAMPLE_DURATION_SECONDS,
        SHOWCASE_FRAMES_PER_SECOND,
    )
    plan = plan_scenario(definition)
    vehicles = tuple(
        replace(vehicle, cargo=variant.cargo) if vehicle.role == Role.TARGET else vehicle for vehicle in plan.vehicles
    )
    loaded = replace(plan, vehicles=vehicles)
    return loaded if variant.view.junction is None else clear_the_lane(loaded)


def rgb_of(bgra: bytes, width: int, height: int) -> bytes:
    return np.frombuffer(bgra, dtype=np.uint8).reshape(height, width, 4)[:, :, 2::-1].tobytes()


@dataclass(frozen=True)
class Watch:
    best: Sighting | None
    best_shot: Shot | None
    nearest_to_the_aim: Shot | None
    cargo_fits: tuple[CargoFit, ...]


def cargo_problems(fits: tuple[CargoFit, ...], target: str) -> list[str]:
    placement = cargo_placement(fits, target)
    if placement is None:
        return ["the cargo of the target is never found above the roof"]
    complaint = misplacement(placement)
    return [] if complaint is None else [f"the cargo of the target {complaint}"]


def stands_at_the_light(
    shot: Shot, camera: CameraModel, pose: CameraPose, annotation: VehicleAnnotation, moved_meters: float
) -> bool:
    if moved_meters > STILL_BETWEEN_FRAMES_METERS or annotation.cargo_pixels < MINIMUM_CARGO_PIXELS:
        return False
    if annotation.box.width < MINIMUM_TARGET_WIDTH_SHARE * camera.width:
        return False
    return light_pixels(shot, camera, pose) >= MINIMUM_LIGHT_PIXELS


def watch_target(
    recording: Recording, target: str, aim_distance_meters: float, pose: CameraPose | None = None
) -> Watch:
    best: Sighting | None = None
    best_shot: Shot | None = None
    nearest: Shot | None = None
    nearest_gap = float("inf")
    previous: VehicleSolid | None = None
    last_seen: int | None = None
    fits: list[CargoFit] = []
    for index, shot in enumerate(recording.shots()):
        solid = next((vehicle for vehicle in shot.vehicles if vehicle.identity == target), None)
        if solid is None:
            if previous is not None:
                break
            continue
        moved = float("inf") if previous is None else math.dist(previous.body.center, solid.body.center)
        previous = solid
        gap = abs(solid.body.center[0] - aim_distance_meters)
        if gap < nearest_gap:
            nearest, nearest_gap = shot, gap
        observation = observe(shot.sensors, recording.camera, shot.vehicles, MINIMUM_WIDTH_PIXELS)
        fits.extend(observation.cargo_fits)
        item = next((found for found in observation.annotations if found.identity == target), None)
        if item is None or not is_countable(item):
            if pose is None and last_seen is not None and index - last_seen > FRAMES_AFTER_THE_TARGET_LEFT:
                break
            continue
        last_seen = index
        if item.visible_share < MINIMUM_UNOBSTRUCTED_SHARE or not fits_the_frame(solid, recording.camera):
            continue
        if pose is not None and not stands_at_the_light(shot, recording.camera, pose, item, moved):
            continue
        if best is None or item.box.width > best.annotation.box.width:
            best, best_shot = Sighting(index, item, observation.unclaimed_pixels), shot
    return Watch(best, best_shot, nearest, tuple(fits))


def save_picture(path: Path, shot: Shot, camera: CameraModel) -> None:
    picture = rgb_of(shot.bgra, camera.width, camera.height)
    path.write_bytes(encode_png(picture, camera.width, camera.height))


def scout_keeper(folder: Path, sample: str, camera: CameraModel) -> KeepScout:
    def keep(shot: Shot, junction_id: int, camera_index: int) -> Mapping[str, object]:
        name = f"{SCOUTING_FOLDER}/sample-{sample}-junction-{junction_id}-camera-{camera_index}.png"
        try:
            (folder / SCOUTING_FOLDER).mkdir(exist_ok=True)
            save_picture(folder / name, shot, camera)
        except Exception as error:
            traceback.print_exc()
            return {"photo_error": str(error)}
        return {"photo": name}

    return keep


def capture_sample(
    variant: SampleVariant, simulator: Simulator, results: Path, clock: Callable[[], float] = time.monotonic
) -> Mapping[str, object]:
    started = clock()
    folder = samples_folder(results)
    folder.mkdir(parents=True, exist_ok=True)
    plan = sample_plan(variant)
    target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
    with simulator.record(plan, variant.view) as recording:
        camera = recording.camera
        junction = variant.view.junction
        searched = clock()
        keep = scout_keeper(folder, variant.name, camera)
        framing = None if junction is None else frame_the_junction(recording, plan, junction, keep)
        junction_seconds = round(clock() - searched, 1)
        if framing is not None and framing.found is None:
            watch = Watch(None, None, None, ())
            problems = [NO_JUNCTION]
        else:
            pose = None if framing is None or framing.found is None else framing.found[1]
            watch = watch_target(recording, target.identity, variant.view.viewpoint.aim_distance_meters, pose)
            problems = cargo_problems(watch.cargo_fits, target.identity)
            if framing is not None and recording.traffic.light is not None:
                problems.append(recording.traffic.light)
            if watch.best is None:
                problems.append(NEVER_WHOLE if framing is None else NEVER_AT_THE_LIGHT)
        best, shot = watch.best, watch.best_shot or watch.nearest_to_the_aim
        report: dict[str, object] = {
            "sample": variant.name,
            "seed": variant.seed,
            "weather": variant.weather,
            "cargo": variant.cargo,
            "model": target.model,
            "color": target.color,
            "profile": variant.view.profile,
            "viewpoint": {
                "height_meters": variant.view.viewpoint.height_meters,
                "lateral_meters": variant.view.viewpoint.lateral_meters,
                "aim_distance_meters": variant.view.viewpoint.aim_distance_meters,
                "field_of_view_degrees": variant.view.viewpoint.field_of_view_degrees,
                "spot_offset": variant.view.spot_offset,
            },
            "low_sun": None if variant.view.sun is None else asdict(variant.view.sun),
            "junction": junction,
            "recording": dict(recording.details),
            "passed": best is not None and not problems,
            "problems": problems,
        }
        if framing is not None:
            report |= {"junction_seconds": junction_seconds, "junction_scouting": framing.scouting}
        if shot is not None:
            name = f"sample-{variant.name}.png"
            save_picture(folder / name, shot, camera)
            save_sensors(folder / f"sample-{variant.name}.npz", shot)
            report["file"] = name
        if best is not None:
            report |= {
                "frame_index": best.index,
                "target": annotation_document(best.annotation),
                "target_width_share": round(best.annotation.box.width / camera.width, 4),
                "largest_unclaimed_vehicle_pixels": best.unclaimed_pixels,
            }
        report["wall_seconds"] = round(clock() - started, 1)
        write_json(folder / f"sample-{variant.name}.json", report)
    return report


def capture_samples(
    variants: tuple[SampleVariant, ...], simulator: Simulator, results: Path
) -> list[Mapping[str, object]]:
    reports: list[Mapping[str, object]] = []
    for variant in variants:
        try:
            reports.append(capture_sample(variant, simulator, results))
        except Exception as error:
            traceback.print_exc()
            failure: dict[str, object] = {"sample": variant.name, "passed": False, "error": str(error)}
            samples_folder(results).mkdir(parents=True, exist_ok=True)
            write_json(samples_folder(results) / f"sample-{variant.name}.json", failure)
            reports.append(failure)
    return reports
