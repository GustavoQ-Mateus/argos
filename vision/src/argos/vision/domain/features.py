from dataclasses import dataclass
from enum import StrEnum
from typing import Self


class VehicleType(StrEnum):
    CAR = "car"
    MOTORCYCLE = "motorcycle"
    TRUCK = "truck"
    BUS = "bus"
    VAN = "van"
    UTILITY = "utility"


class BodyStyle(StrEnum):
    SUV = "suv"
    HATCHBACK = "hatchback"
    SEDAN = "sedan"
    COUPE = "coupe"
    WAGON = "wagon"


class Color(StrEnum):
    BLACK = "black"
    WHITE = "white"
    GRAY = "gray"
    SILVER = "silver"
    RED = "red"
    BLUE = "blue"
    GREEN = "green"
    YELLOW = "yellow"
    ORANGE = "orange"
    BROWN = "brown"


class Feature(StrEnum):
    LICENSE_PLATE = "license_plate"
    VEHICLE_TYPE = "vehicle_type"
    BODY_STYLE = "body_style"
    MAKE = "make"
    MODEL = "model"
    COLOR = "color"
    DAMAGE = "damage"
    DEFECT = "defect"
    PART_ANOMALY = "part_anomaly"
    WHEELS = "wheels"
    WINDOW_TINT = "window_tint"
    ACCESSORY = "accessory"
    STICKER = "sticker"
    CARGO = "cargo"
    CONDITION = "condition"


class NotObservedReason(StrEnum):
    SMALL_IMAGE = "small_image"
    PART_OUT_OF_VIEW = "part_out_of_view"
    LOW_CONFIDENCE = "low_confidence"
    NOT_SUPPORTED_YET = "not_supported_yet"


FeatureValue = VehicleType | BodyStyle | Color | bool | str


@dataclass(frozen=True, slots=True)
class BoundingBox:
    left: float
    top: float
    width: float
    height: float

    def __post_init__(self) -> None:
        if self.width < 0 or self.height < 0:
            raise ValueError("a box cannot have a negative size")


@dataclass(frozen=True, slots=True)
class FeatureRegion:
    time_seconds: float
    box: BoundingBox
    confidence: float
    part: str


@dataclass(frozen=True, slots=True)
class ObservedFeature:
    feature: Feature
    value: FeatureValue | None
    confidence: float | None
    not_observed_reason: NotObservedReason | None
    regions: tuple[FeatureRegion, ...] = ()

    def __post_init__(self) -> None:
        if (self.value is None) == (self.not_observed_reason is None):
            raise ValueError("an observed feature has either a value or a reason")
        if (self.value is None) != (self.confidence is None):
            raise ValueError("only a value has a confidence")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")

    @classmethod
    def observed(cls, feature: Feature, value: FeatureValue, confidence: float) -> Self:
        return cls(feature, value, confidence, None)

    @classmethod
    def not_observed(cls, feature: Feature, reason: NotObservedReason) -> Self:
        return cls(feature, None, None, reason)

    @property
    def is_observed(self) -> bool:
        return self.value is not None
