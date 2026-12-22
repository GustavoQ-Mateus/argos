from collections.abc import Mapping, Sequence
from importlib.metadata import version as installed_version
from typing import Protocol, Self

import numpy as np
import supervision as sv
from trackers import ByteTrackTracker, OCSORTTracker

from argos.vision.domain.detection import Detection, TrackedDetection
from argos.vision.domain.features import BoundingBox, VehicleType
from argos.vision.domain.records import ModelVersion

UNCONFIRMED_TRACK = -1
VEHICLE_TYPES = tuple(VehicleType)
TRACKER_NAMES = ("ocsort", "bytetrack")


class LibraryTracker(Protocol):
    def update(self, detections: sv.Detections) -> sv.Detections: ...

    def reset(self) -> None: ...


class TrackerAdapter:
    def __init__(self, name: str, tracker: LibraryTracker, parameters: Mapping[str, float]) -> None:
        self._name = name
        self._tracker = tracker
        self._parameters = parameters

    @classmethod
    def build(cls, name: str, frame_rate: float, parameters: Mapping[str, float]) -> Self:
        settings = {key: int(value) if float(value).is_integer() else value for key, value in parameters.items()}
        if name == "ocsort":
            return cls(name, OCSORTTracker(frame_rate=frame_rate, **settings), parameters)
        if name == "bytetrack":
            return cls(name, ByteTrackTracker(frame_rate=frame_rate, **settings), parameters)
        raise ValueError(f"the tracker must be one of {', '.join(TRACKER_NAMES)}")

    @property
    def version(self) -> ModelVersion:
        library = f"trackers-{installed_version('trackers')}"
        details = ",".join(f"{key}={value}" for key, value in sorted(self._parameters.items()))
        return ModelVersion(self._name, f"{library};{details}" if details else library)

    def reset(self) -> None:
        self._tracker.reset()

    def update(self, detections: Sequence[Detection]) -> Sequence[TrackedDetection]:
        tracked = self._tracker.update(to_library(detections))
        if tracked.confidence is None or tracked.class_id is None or tracked.tracker_id is None:
            return []
        return [
            TrackedDetection(int(track_id), from_library(corners, float(confidence), int(class_id)))
            for corners, confidence, class_id, track_id in zip(
                tracked.xyxy, tracked.confidence, tracked.class_id, tracked.tracker_id, strict=True
            )
            if track_id != UNCONFIRMED_TRACK
        ]


def to_library(detections: Sequence[Detection]) -> sv.Detections:
    corners = [
        [item.box.left, item.box.top, item.box.left + item.box.width, item.box.top + item.box.height]
        for item in detections
    ]
    return sv.Detections(
        xyxy=np.array(corners, dtype=np.float64).reshape(-1, 4),
        confidence=np.array([item.confidence for item in detections], dtype=np.float64),
        class_id=np.array([VEHICLE_TYPES.index(item.vehicle_type) for item in detections], dtype=np.int64),
    )


def from_library(corners: Sequence[float], confidence: float, class_id: int) -> Detection:
    left, top, right, bottom = (float(corner) for corner in corners)
    return Detection(BoundingBox(left, top, right - left, bottom - top), confidence, VEHICLE_TYPES[class_id])
