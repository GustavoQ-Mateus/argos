from collections.abc import Sequence
from dataclasses import dataclass

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS
from argos.evaluation.domain.ground_truth import VehicleAnnotation, VehicleSolid, annotate
from argos.evaluation.generator.ports import Recording

LOWEST_CHECKED_SHARE = 0.3
HIGHEST_CHECKED_SHARE = 0.8
MAXIMUM_CHECKS = 5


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


def compare_with_the_vehicle_alone(recording: Recording, candidate: Candidate) -> dict[str, object]:
    frame = recording.alone(candidate.frame_index, candidate.solid.identity)
    alone = annotate(frame, recording.camera, [candidate.solid])
    pixels = alone[0].visible_pixels if alone else 0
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
