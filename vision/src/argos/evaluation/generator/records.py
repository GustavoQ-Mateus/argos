import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from argos.evaluation.domain.catalogue import model_named
from argos.evaluation.domain.ground_truth import CameraModel, Observation, UnclaimedRegion, VehicleAnnotation
from argos.evaluation.domain.planner import PlannedVehicle, ScenarioPlan
from argos.evaluation.generator.ports import Shot
from argos.vision import BoundingBox

REPORT_NAME = "report.json"
GROUND_TRUTH_NAME = "ground-truth.json"
VIDEO_NAME = "video.webm"


def scenario_folder(results: Path, scenario_id: str) -> Path:
    return results / "scenarios" / scenario_id


def write_json(path: Path, document: Mapping[str, object]) -> None:
    partial = path.with_name(f"{path.name}.part")
    partial.write_bytes((json.dumps(document, indent=2) + "\n").encode("utf-8"))
    partial.replace(path)


def vehicle_document(vehicle: PlannedVehicle) -> dict[str, object]:
    model = model_named(vehicle.model)
    return {
        "identity": vehicle.identity,
        "model": vehicle.model,
        "vehicle_type": model.vehicle_type,
        "body_style": model.body_style,
        "large": model.large,
        "color": vehicle.color,
        "cargo": vehicle.cargo is not None,
        "cargo_prop": vehicle.cargo,
        "role": vehicle.role,
    }


def box_document(box: BoundingBox) -> dict[str, float]:
    return {"left": box.left, "top": box.top, "width": box.width, "height": box.height}


def unclaimed_document(region: UnclaimedRegion) -> dict[str, object]:
    return {"box": box_document(region.box), "pixels": region.pixels}


def annotation_document(item: VehicleAnnotation) -> dict[str, object]:
    return {
        "identity": item.identity,
        "box": box_document(item.box),
        "visible_share": round(item.visible_share, 4),
        "share_counting_only_vehicles": round(item.share_counting_only_vehicles, 4),
        "visible_pixels": item.visible_pixels,
        "cargo_pixels": item.cargo_pixels,
    }


def ground_truth_document(
    plan: ScenarioPlan, camera: CameraModel, observations: Sequence[Observation]
) -> dict[str, object]:
    definition = plan.definition
    return {
        "scenario": definition.id,
        "usage": definition.usage,
        "seed": definition.seed,
        "frames_per_second": definition.frames_per_second,
        "width": camera.width,
        "height": camera.height,
        "vehicles": [vehicle_document(vehicle) for vehicle in plan.vehicles],
        "frames": [
            {
                "frame_index": index,
                "time_seconds": round(index / definition.frames_per_second, 4),
                "vehicles": [annotation_document(item) for item in observation.annotations],
                "unclaimed": [unclaimed_document(region) for region in observation.unclaimed],
            }
            for index, observation in enumerate(observations)
        ],
    }


def save_sensors(path: Path, shot: Shot) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    corners = np.array([vehicle.body.corners() for vehicle in shot.vehicles]).reshape(-1, 8, 3)
    identities = np.array([vehicle.identity for vehicle in shot.vehicles])
    np.savez_compressed(
        path,
        tags=shot.sensors.tags,
        instances=shot.sensors.instances,
        depth=shot.sensors.depth,
        corners=corners,
        identities=identities,
    )
