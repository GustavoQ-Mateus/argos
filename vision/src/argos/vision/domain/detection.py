from dataclasses import dataclass

from argos.vision.domain.features import BoundingBox, VehicleType


@dataclass(frozen=True, slots=True)
class Detection:
    box: BoundingBox
    confidence: float
    vehicle_type: VehicleType


@dataclass(frozen=True, slots=True)
class TrackedDetection:
    track_id: int
    detection: Detection
