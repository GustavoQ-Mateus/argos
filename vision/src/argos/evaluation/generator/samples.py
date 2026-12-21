import time
import traceback
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS, is_countable
from argos.evaluation.domain.ground_truth import VehicleAnnotation, VehicleSolid, annotate, observe
from argos.evaluation.domain.planner import Role, ScenarioPlan, plan_scenario
from argos.evaluation.domain.png import encode_png
from argos.evaluation.domain.scenario import SHOWCASE_FRAMES_PER_SECOND, ScenarioDefinition, Usage
from argos.evaluation.domain.views import SampleVariant
from argos.evaluation.generator.ports import Recording, Shot, Simulator
from argos.evaluation.generator.records import annotation_document, save_sensors, write_json

SAMPLE_DURATION_SECONDS = 40
FRAMES_AFTER_THE_TARGET_LEFT = SHOWCASE_FRAMES_PER_SECOND
FRAMES_BETWEEN_CHECKS = SHOWCASE_FRAMES_PER_SECOND // 2
MAXIMUM_CHECKS = 5


@dataclass(frozen=True)
class Sighting:
    index: int
    annotation: VehicleAnnotation
    solid: VehicleSolid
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
    target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
    first = plan.vehicles[0]
    leading = replace(target, cargo=variant.cargo, entry_seconds=first.entry_seconds, lane=first.lane)
    return replace(plan, vehicles=(leading,))


def rgb_of(bgra: bytes, width: int, height: int) -> bytes:
    return np.frombuffer(bgra, dtype=np.uint8).reshape(height, width, 4)[:, :, 2::-1].tobytes()


def watch_target(recording: Recording, target: str) -> tuple[Sighting | None, Shot | None, list[Sighting]]:
    best: Sighting | None = None
    best_shot: Shot | None = None
    checks: list[Sighting] = []
    last_seen: int | None = None
    for index, shot in enumerate(recording.shots()):
        solid = next((vehicle for vehicle in shot.vehicles if vehicle.identity == target), None)
        if solid is None:
            continue
        observation = observe(shot.sensors, recording.camera, shot.vehicles, MINIMUM_WIDTH_PIXELS)
        item = next((found for found in observation.annotations if found.identity == target), None)
        if item is None or not is_countable(item):
            if last_seen is not None and index - last_seen > FRAMES_AFTER_THE_TARGET_LEFT:
                break
            continue
        last_seen = index
        sighting = Sighting(index, item, solid, observation.unclaimed_pixels)
        if best is None or item.box.width > best.annotation.box.width:
            best, best_shot = sighting, shot
        if len(checks) < MAXIMUM_CHECKS and (not checks or index - checks[-1].index >= FRAMES_BETWEEN_CHECKS):
            checks.append(sighting)
    return best, best_shot, checks


def compare_with_the_vehicle_alone(recording: Recording, sighting: Sighting) -> dict[str, object]:
    frame = recording.alone(sighting.index, sighting.solid.identity)
    alone = annotate(frame, recording.camera, [sighting.solid])
    pixels = alone[0].visible_pixels if alone else 0
    return {
        "frame_index": sighting.index,
        "estimated_visible_share": round(sighting.annotation.visible_share, 4),
        "pixels": sighting.annotation.visible_pixels,
        "pixels_alone": pixels,
        "measured_visible_share": round(sighting.annotation.visible_pixels / pixels, 4) if pixels else None,
    }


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
        best, shot, checks = watch_target(recording, target.identity)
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
            "recording": dict(recording.details),
            "passed": best is not None,
        }
        if best is not None and shot is not None:
            name = f"sample-{variant.name}.png"
            picture = rgb_of(shot.bgra, camera.width, camera.height)
            (folder / name).write_bytes(encode_png(picture, camera.width, camera.height))
            save_sensors(folder / f"sample-{variant.name}.npz", shot)
            report |= {
                "file": name,
                "frame_index": best.index,
                "target": annotation_document(best.annotation),
                "target_width_share": round(best.annotation.box.width / camera.width, 4),
                "largest_unclaimed_vehicle_pixels": best.unclaimed_pixels,
                "alone_checks": [compare_with_the_vehicle_alone(recording, check) for check in checks],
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
