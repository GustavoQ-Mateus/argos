import traceback
from collections.abc import Sequence
from dataclasses import dataclass, replace

from argos.evaluation.domain.acceptance import MINIMUM_VISIBLE_SHARE, MINIMUM_WIDTH_PIXELS
from argos.evaluation.domain.ground_truth import VehicleAnnotation, VehicleSolid, annotate
from argos.evaluation.generator.ports import Recording

LOWEST_CHECKED_SHARE = 0.3
HIGHEST_CHECKED_SHARE = 0.8
MAXIMUM_CHECKS = 5
MAXIMUM_HIDDEN_MEASUREMENTS = 100
POSE_DECIMALS = 2
type Pose = tuple[str, tuple[float, ...]]


@dataclass(frozen=True, slots=True)
class Candidate:
    frame_index: int
    annotation: VehicleAnnotation
    solid: VehicleSolid


def partly_hidden(annotation: VehicleAnnotation) -> bool:
    in_band = LOWEST_CHECKED_SHARE <= annotation.share_counting_only_vehicles <= HIGHEST_CHECKED_SHARE
    return in_band and annotation.box.width >= MINIMUM_WIDTH_PIXELS


def pick_candidates(
    frames: Sequence[Sequence[VehicleAnnotation]], solids: Sequence[Sequence[VehicleSolid]]
) -> list[Candidate]:
    best: dict[str, Candidate] = {}
    for index, annotations in enumerate(frames):
        for item in annotations:
            if not partly_hidden(item):
                continue
            current = best.get(item.identity)
            if current is None or item.box.width > current.annotation.box.width:
                solid = next(vehicle for vehicle in solids[index] if vehicle.identity == item.identity)
                best[item.identity] = Candidate(index, item, solid)
    widest = sorted(best.values(), key=lambda candidate: -candidate.annotation.box.width)
    return sorted(widest[:MAXIMUM_CHECKS], key=lambda candidate: candidate.frame_index)


def pixels_of_the_vehicle_alone(recording: Recording, frame_index: int, solid: VehicleSolid) -> int:
    frame = recording.alone(frame_index, solid.identity)
    alone = annotate(frame, recording.camera, [solid])
    return alone[0].visible_pixels if alone else 0


def seems_mostly_hidden(annotation: VehicleAnnotation) -> bool:
    return annotation.box.width >= MINIMUM_WIDTH_PIXELS and annotation.visible_share < MINIMUM_VISIBLE_SHARE


def with_measured_share(annotation: VehicleAnnotation, pixels_alone: int) -> VehicleAnnotation:
    pixels = annotation.visible_pixels
    not_hidden_by_vehicles = max(pixels_alone, pixels)
    hidden_by_the_scene = max(0.0, pixels / annotation.visible_share - pixels / annotation.share_counting_only_vehicles)
    return replace(
        annotation,
        visible_share=pixels / (not_hidden_by_vehicles + hidden_by_the_scene),
        share_counting_only_vehicles=pixels / not_hidden_by_vehicles,
    )


def worth_measuring(annotation: VehicleAnnotation) -> bool:
    if not seems_mostly_hidden(annotation):
        return False
    best_case = with_measured_share(annotation, annotation.visible_pixels)
    return best_case.visible_share >= MINIMUM_VISIBLE_SHARE


def pose_of(solid: VehicleSolid) -> Pose:
    values = (*solid.body.center, *(value for axis in solid.body.half_axes for value in axis))
    return solid.identity, tuple(round(value, POSE_DECIMALS) for value in values)


def solid_of(solids: Sequence[VehicleSolid], identity: str) -> VehicleSolid:
    return next(vehicle for vehicle in solids if vehicle.identity == identity)


def measurements_needed(
    frames: Sequence[Sequence[VehicleAnnotation]], solids: Sequence[Sequence[VehicleSolid]]
) -> int:
    return len(
        {
            pose_of(solid_of(solids[index], item.identity))
            for index, annotations in enumerate(frames)
            for item in annotations
            if worth_measuring(item)
        }
    )


def measure_hidden_vehicles(
    recording: Recording,
    frames: Sequence[Sequence[VehicleAnnotation]],
    solids: Sequence[Sequence[VehicleSolid]],
) -> tuple[list[list[VehicleAnnotation]], list[dict[str, object]]]:
    measured_frames = [list(annotations) for annotations in frames]
    measurements: list[dict[str, object]] = []
    pixels_by_pose: dict[Pose, int] = {}
    for index, annotations in enumerate(measured_frames):
        for position, item in enumerate(annotations):
            if not worth_measuring(item):
                continue
            entry: dict[str, object] = {
                "frame_index": index,
                "identity": item.identity,
                "estimated": round(item.visible_share, 4),
            }
            measurements.append(entry)
            try:
                solid = solid_of(solids[index], item.identity)
                pose = pose_of(solid)
                if pose not in pixels_by_pose:
                    pixels_by_pose[pose] = pixels_of_the_vehicle_alone(recording, index, solid)
                pixels = pixels_by_pose[pose]
                if not pixels:
                    raise RuntimeError("the vehicle alone has no visible pixel")
            except Exception as error:
                traceback.print_exc()
                entry["error"] = str(error)
                continue
            annotations[position] = with_measured_share(item, pixels)
            entry["measured"] = round(annotations[position].visible_share, 4)
    return measured_frames, measurements


def compare_with_the_vehicle_alone(recording: Recording, candidate: Candidate) -> dict[str, object]:
    pixels = pixels_of_the_vehicle_alone(recording, candidate.frame_index, candidate.solid)
    estimated = candidate.annotation.share_counting_only_vehicles
    measured = candidate.annotation.visible_pixels / pixels if pixels else None
    return {
        "frame_index": candidate.frame_index,
        "identity": candidate.solid.identity,
        "estimated_visible_share": round(candidate.annotation.visible_share, 4),
        "estimated_share_counting_only_vehicles": round(estimated, 4),
        "measured_visible_share": None if measured is None else round(measured, 4),
        "difference": None if measured is None else round(estimated - measured, 4),
        "pixels": candidate.annotation.visible_pixels,
        "pixels_alone": pixels,
    }
