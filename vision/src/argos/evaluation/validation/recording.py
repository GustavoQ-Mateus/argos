import itertools
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from argos.vision.domain.detection import Detection
from argos.vision.domain.features import BoundingBox, VehicleType
from argos.vision.domain.ports import Detector, FrameSource
from argos.vision.domain.process import FRAME_BATCH_SIZE
from argos.vision.domain.records import ModelVersion

FORMAT: Final = 1
DETECTION_FIELDS: Final = 6


@dataclass(frozen=True, slots=True)
class Recording:
    version: ModelVersion
    floor: float
    frames: tuple[tuple[Detection, ...], ...]


def record(source: FrameSource, detector: Detector, floor: float) -> Recording:
    frames: list[tuple[Detection, ...]] = []
    for batch in itertools.batched(source.frames(), FRAME_BATCH_SIZE, strict=False):
        frames += [tuple(found) for found in detector.detect(list(batch))]
    return Recording(detector.version, floor, tuple(frames))


def save_recording(path: Path, recording: Recording, key: Mapping[str, str | float]) -> None:
    document = {
        "format": FORMAT,
        "key": dict(key),
        "version": [
            recording.version.name,
            recording.version.version,
            recording.version.sha256,
            recording.version.precision,
        ],
        "floor": recording.floor,
        "frames": [[_row_of(found) for found in detections] for detections in recording.frames],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def load_recording(path: Path, key: Mapping[str, str | float]) -> Recording | None:
    if not path.is_file():
        return None
    document = json.loads(path.read_text(encoding="utf-8"))
    if document["format"] != FORMAT or document["key"] != dict(key):
        return None
    name, version, sha256, precision = document["version"]
    frames = tuple(tuple(_detection_of(row) for row in rows) for rows in document["frames"])
    return Recording(ModelVersion(name, version, sha256, precision), float(document["floor"]), frames)


def _row_of(found: Detection) -> list[float | str]:
    box = found.box
    return [box.left, box.top, box.width, box.height, found.confidence, found.vehicle_type.value]


def _detection_of(row: list[float | str]) -> Detection:
    left, top, width, height, confidence, vehicle_type = row
    return Detection(
        BoundingBox(float(left), float(top), float(width), float(height)),
        float(confidence),
        VehicleType(str(vehicle_type)),
    )
