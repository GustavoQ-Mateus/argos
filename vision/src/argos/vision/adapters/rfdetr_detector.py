from collections.abc import Sequence
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import Self

import supervision as sv
import torch
from rfdetr import RFDETR, RFDETRMedium, RFDETRNano, RFDETRSmall
from rfdetr.assets.coco_classes import COCO_CLASSES

from argos.platform.models import PinnedModel, require_model
from argos.vision.adapters.pinned_models import DETECTORS
from argos.vision.domain.detection import Detection
from argos.vision.domain.features import BoundingBox, VehicleType
from argos.vision.domain.records import ModelVersion
from argos.vision.domain.video import Frame

VEHICLE_BY_COCO_NAME = {
    "car": VehicleType.CAR,
    "motorcycle": VehicleType.MOTORCYCLE,
    "bus": VehicleType.BUS,
    "truck": VehicleType.TRUCK,
}
VEHICLE_BY_COCO_ID = {
    class_id: VEHICLE_BY_COCO_NAME[name] for class_id, name in COCO_CLASSES.items() if name in VEHICLE_BY_COCO_NAME
}
MODEL_CLASSES = {"nano": RFDETRNano, "small": RFDETRSmall, "medium": RFDETRMedium}
PRECISIONS = ("fp32", "fp16")


class RfdetrDetector:
    def __init__(self, model: RFDETR, pinned: PinnedModel, precision: str, threshold: float) -> None:
        self._model = model
        self._pinned = pinned
        self._precision = precision
        self._threshold = threshold

    @classmethod
    def load(cls, models_dir: Path, size: str, precision: str, threshold: float) -> Self:
        if size not in MODEL_CLASSES:
            raise ValueError(f"the detector size must be one of {', '.join(MODEL_CLASSES)}")
        if precision not in PRECISIONS:
            raise ValueError(f"the precision must be one of {', '.join(PRECISIONS)}")
        pinned = next(model for model in DETECTORS if model.name == f"rfdetr-{size}")
        folder = require_model(pinned, models_dir)
        weights = folder / pinned.files[0].name
        return cls(MODEL_CLASSES[size](pretrain_weights=str(weights)), pinned, precision, threshold)

    @property
    def version(self) -> ModelVersion:
        return ModelVersion(self._pinned.name, self._pinned.version, self._pinned.files[0].sha256, self._precision)

    def detect(self, frames: Sequence[Frame]) -> Sequence[Sequence[Detection]]:
        with self._precision_context():
            found = self._model.predict(list(frames), threshold=self._threshold, include_source_image=False)
        return [vehicles_of(detections) for detections in found]

    def _precision_context(self) -> AbstractContextManager[object]:
        if self._precision == "fp16":
            return torch.autocast("cuda", dtype=torch.float16)
        return nullcontext()


def vehicles_of(detections: sv.Detections) -> list[Detection]:
    if detections.confidence is None or detections.class_id is None:
        return []
    found: list[Detection] = []
    for corners, confidence, class_id in zip(detections.xyxy, detections.confidence, detections.class_id, strict=True):
        vehicle_type = VEHICLE_BY_COCO_ID.get(int(class_id))
        if vehicle_type is None:
            continue
        left, top, right, bottom = (float(corner) for corner in corners)
        found.append(Detection(BoundingBox(left, top, right - left, bottom - top), float(confidence), vehicle_type))
    return found
