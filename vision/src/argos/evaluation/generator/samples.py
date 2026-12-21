import time
import traceback
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS, cargo_placement, is_countable, misplacement
from argos.evaluation.domain.ground_truth import (
    NEAR_PLANE_METERS,
    CameraModel,
    CargoFit,
    VehicleAnnotation,
    VehicleSolid,
    observe,
)
from argos.evaluation.domain.planner import Role, ScenarioPlan, plan_scenario
from argos.evaluation.domain.png import encode_png
from argos.evaluation.domain.scenario import SHOWCASE_FRAMES_PER_SECOND, ScenarioDefinition, Usage
from argos.evaluation.domain.views import SampleVariant
from argos.evaluation.generator.ports import Recording, Shot, Simulator
from argos.evaluation.generator.records import annotation_document, save_sensors, write_json

SAMPLE_DURATION_SECONDS = 40
FRAMES_AFTER_THE_TARGET_LEFT = SHOWCASE_FRAMES_PER_SECOND
FRAME_MARGIN_SHARE = 0.03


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
    if variant.traffic:
        vehicles = tuple(
            replace(vehicle, cargo=variant.cargo) if vehicle.role == Role.TARGET else vehicle
            for vehicle in plan.vehicles
        )
        return replace(plan, vehicles=vehicles)
    target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
    first = plan.vehicles[0]
    leading = replace(target, cargo=variant.cargo, entry_seconds=first.entry_seconds, lane=first.lane)
    return replace(plan, vehicles=(leading,))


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


def fits_the_frame(solid: VehicleSolid, camera: CameraModel) -> bool:
    boxes = [solid.body] if solid.cargo is None else [solid.body, solid.cargo]
    corners = np.concatenate([box.corners() for box in boxes])
    forward = corners[:, 0]
    if np.any(forward <= NEAR_PLANE_METERS):
        return False
    columns = camera.width / 2.0 + camera.focal_length * corners[:, 1] / forward
    rows = camera.height / 2.0 - camera.focal_length * corners[:, 2] / forward
    side, edge = camera.width * FRAME_MARGIN_SHARE, camera.height * FRAME_MARGIN_SHARE
    across = columns.min() >= side and columns.max() <= camera.width - side
    return bool(across and rows.min() >= edge and rows.max() <= camera.height - edge)


def watch_target(recording: Recording, target: str, aim_distance_meters: float) -> Watch:
    best: Sighting | None = None
    best_shot: Shot | None = None
    nearest: Shot | None = None
    nearest_gap = float("inf")
    entered = False
    last_seen: int | None = None
    fits: list[CargoFit] = []
    for index, shot in enumerate(recording.shots()):
        solid = next((vehicle for vehicle in shot.vehicles if vehicle.identity == target), None)
        if solid is None:
            if entered:
                break
            continue
        entered = True
        gap = abs(solid.body.center[0] - aim_distance_meters)
        if gap < nearest_gap:
            nearest, nearest_gap = shot, gap
        observation = observe(shot.sensors, recording.camera, shot.vehicles, MINIMUM_WIDTH_PIXELS)
        fits.extend(observation.cargo_fits)
        item = next((found for found in observation.annotations if found.identity == target), None)
        if item is None or not is_countable(item):
            if last_seen is not None and index - last_seen > FRAMES_AFTER_THE_TARGET_LEFT:
                break
            continue
        last_seen = index
        if not fits_the_frame(solid, recording.camera):
            continue
        if best is None or item.box.width > best.annotation.box.width:
            best, best_shot = Sighting(index, item, observation.unclaimed_pixels), shot
    return Watch(best, best_shot, nearest, tuple(fits))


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
        watch = watch_target(recording, target.identity, variant.view.viewpoint.aim_distance_meters)
        best, shot = watch.best, watch.best_shot or watch.nearest_to_the_aim
        problems = cargo_problems(watch.cargo_fits, target.identity)
        if best is None:
            problems.append("the target is never whole and clearly seen in the picture")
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
            "traffic": variant.traffic,
            "low_sun": None if variant.view.sun is None else asdict(variant.view.sun),
            "recording": dict(recording.details),
            "passed": best is not None and not problems,
            "problems": problems,
        }
        if shot is not None:
            name = f"sample-{variant.name}.png"
            picture = rgb_of(shot.bgra, camera.width, camera.height)
            (folder / name).write_bytes(encode_png(picture, camera.width, camera.height))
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
