from collections.abc import Callable, Mapping
from dataclasses import dataclass

import numpy as np

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS
from argos.evaluation.domain.framing import MINIMUM_UNOBSTRUCTED_SHARE, fits_the_frame, project
from argos.evaluation.domain.ground_truth import CameraModel, observe
from argos.evaluation.domain.junction import CameraPose, StopPoint, camera_poses, distinct_junctions
from argos.evaluation.domain.planner import Role, ScenarioPlan
from argos.evaluation.generator.ports import Recording, Shot

LIGHT_TAG = 7
MINIMUM_LIGHT_PIXELS = 30
SCOUTS_PER_JUNCTION = 6
JUNCTION_SAMPLES = 3
NO_JUNCTION = "no junction shows the target stopped at the light with both unobstructed"


type KeepScout = Callable[[Shot, int, int], Mapping[str, object]]


@dataclass(frozen=True, slots=True)
class Framing:
    found: tuple[StopPoint, CameraPose] | None
    scouting: list[dict[str, object]]


def projected_light_box(camera: CameraModel, pose: CameraPose) -> tuple[int, int, int, int]:
    columns, rows, _ = project(pose.position, pose.pitch_degrees, pose.yaw_degrees, camera, pose.light_points)
    left, top = max(0, int(columns.min())), max(0, int(rows.min()))
    return left, top, max(0, int(np.ceil(columns.max()))), max(0, int(np.ceil(rows.max())))


def light_tag_box(shot: Shot) -> list[int] | None:
    rows, columns = np.nonzero(shot.sensors.tags == LIGHT_TAG)
    if not rows.size:
        return None
    return [int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1]


def light_pixels(shot: Shot, camera: CameraModel, pose: CameraPose) -> int:
    left, top, right, bottom = projected_light_box(camera, pose)
    return int(np.count_nonzero(shot.sensors.tags[top:bottom, left:right] == LIGHT_TAG))


def judge(shot: Shot, camera: CameraModel, pose: CameraPose, target: str) -> tuple[bool, dict[str, object]]:
    observation = observe(shot.sensors, camera, shot.vehicles, MINIMUM_WIDTH_PIXELS)
    item = next((found for found in observation.annotations if found.identity == target), None)
    solid = next(vehicle for vehicle in shot.vehicles if vehicle.identity == target)
    share = 0.0 if item is None else item.visible_share
    fits = fits_the_frame(solid, camera)
    pixels = light_pixels(shot, camera, pose)
    passed = share >= MINIMUM_UNOBSTRUCTED_SHARE and fits and pixels >= MINIMUM_LIGHT_PIXELS
    return passed, {"visible_share": round(share, 4), "fits": fits, "light_pixels": pixels}


def frame_the_junction(recording: Recording, plan: ScenarioPlan, rank: int, keep: KeepScout | None = None) -> Framing:
    target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
    scouting: list[dict[str, object]] = []
    tags_recorded = False
    for point in distinct_junctions(recording.stop_points())[rank::JUNCTION_SAMPLES]:
        for index, pose in enumerate(camera_poses(point, recording.camera)[:SCOUTS_PER_JUNCTION]):
            shot = recording.stage(point, pose, target)
            entry: dict[str, object] = {"junction_id": point.junction_id, "pose": index, "placed": shot is not None}
            scouting.append(entry)
            if shot is None:
                continue
            if keep is not None:
                entry |= keep(shot, point.junction_id, index)
            passed, judgement = judge(shot, recording.camera, pose, target.identity)
            entry |= judgement
            if not tags_recorded:
                entry["light_tag_box"] = light_tag_box(shot)
                entry["projected_light_box"] = list(projected_light_box(recording.camera, pose))
                tags_recorded = True
            if passed:
                recording.film_at(point, pose)
                return Framing((point, pose), scouting)
    return Framing(None, scouting)
