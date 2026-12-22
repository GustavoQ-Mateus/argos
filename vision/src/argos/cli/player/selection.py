from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from google.protobuf import json_format

from argos.cli.player.timeline import track_by_frame
from argos.contract.vision.v1 import vision_pb2
from argos.matching.adapters.search_contract import CONTRACT_VERSION
from argos.matching.domain.comparison import Outcome
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    FeatureValue,
    NotObservedReason,
    TrackedBox,
    VehicleType,
)

FEATURE_PREFIX = "FEATURE_"
OUTCOME_PREFIX = "COMPARISON_OUTCOME_"
REASON_PREFIX = "NOT_OBSERVED_REASON_"
VALUE_KINDS = {
    "vehicle_type": (vision_pb2.VehicleType, VehicleType, "VEHICLE_TYPE_"),
    "body_style": (vision_pb2.BodyStyle, BodyStyle, "BODY_STYLE_"),
    "color": (vision_pb2.Color, Color, "COLOR_"),
}
UNSPECIFIED = "UNSPECIFIED"


class PlayerInputError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class PlayerComparison:
    feature: Feature
    outcome: Outcome
    confidence: float | None
    reason: NotObservedReason | None
    observed: FeatureValue | None = None


@dataclass(frozen=True, slots=True)
class Traits:
    vehicle_type: VehicleType | None = None
    body_style: BodyStyle | None = None
    color: Color | None = None


@dataclass(frozen=True, slots=True)
class OtherPassage:
    passage_id: str
    traits: Traits
    start_seconds: float
    end_seconds: float
    track: Mapping[int, TrackedBox]


@dataclass(frozen=True, slots=True)
class Selection:
    video_path: str
    camera_id: str
    frames_per_second: float
    frame_size: tuple[int, int]
    passage_id: str
    position: int
    confidence: float
    boxes: tuple[TrackedBox, ...]
    comparisons: tuple[PlayerComparison, ...]
    query_text: str = ""
    others: tuple[OtherPassage, ...] = ()
    traits: Traits = Traits()
    start_seconds: float = 0.0
    end_seconds: float = 0.0
    duration_seconds: float = 0.0


def load_selection(path: Path, position: int) -> Selection:
    result = read_result(path)
    candidate = next((item for item in result.candidates if item.position == position), None)
    if candidate is None:
        raise PlayerInputError(f"the result has no candidate {position}")
    video = next((item for item in result.videos if item.camera_id == candidate.passage.camera_id), None)
    if video is None:
        raise PlayerInputError(f"the result has no video for the camera {candidate.passage.camera_id}")
    seen = observed_values(candidate.passage)
    return Selection(
        video.path,
        video.camera_id,
        video.frames_per_second,
        (video.width, video.height),
        candidate.passage.passage_id,
        candidate.position,
        candidate.confidence,
        tuple(tracked_box_of(box) for box in candidate.passage.boxes),
        tuple(comparison_of(comparison, seen) for comparison in candidate.comparisons),
        result.query.text,
        tuple(
            other_of(item.passage)
            for item in result.candidates
            if item.position != position and item.passage.camera_id == candidate.passage.camera_id
        ),
        traits_of(seen),
        candidate.passage.start_seconds,
        candidate.passage.end_seconds,
        video.duration_seconds,
    )


def read_result(path: Path) -> vision_pb2.SearchResult:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise PlayerInputError(f"the file {path.name} cannot be read") from error
    try:
        result = json_format.Parse(text, vision_pb2.SearchResult())
    except json_format.ParseError as error:
        raise PlayerInputError(f"the file {path.name} is not a search result") from error
    if result.contract_version != CONTRACT_VERSION:
        raise PlayerInputError(f"the file {path.name} is not a search result of {CONTRACT_VERSION}")
    return result


def tracked_box_of(box: vision_pb2.TrackedBox) -> TrackedBox:
    area = box.box
    return TrackedBox(
        box.frame_index, box.time_seconds, BoundingBox(area.left, area.top, area.width, area.height), box.confidence
    )


def traits_of(values: dict[Feature, FeatureValue]) -> Traits:
    vehicle_type = values.get(Feature.VEHICLE_TYPE)
    body_style = values.get(Feature.BODY_STYLE)
    color = values.get(Feature.COLOR)
    return Traits(
        vehicle_type if isinstance(vehicle_type, VehicleType) else None,
        body_style if isinstance(body_style, BodyStyle) else None,
        color if isinstance(color, Color) else None,
    )


def other_of(passage: vision_pb2.Passage) -> OtherPassage:
    return OtherPassage(
        passage.passage_id,
        traits_of(observed_values(passage)),
        passage.start_seconds,
        passage.end_seconds,
        track_by_frame(tuple(tracked_box_of(box) for box in passage.boxes)),
    )


def observed_values(passage: vision_pb2.Passage) -> dict[Feature, FeatureValue]:
    values: dict[Feature, FeatureValue] = {}
    for observed in passage.features:
        value = value_of(observed)
        if value is not None:
            values[feature_of(observed.feature)] = value
    return values


def feature_of(number: int) -> Feature:
    try:
        return Feature[vision_pb2.Feature.Name(number).removeprefix(FEATURE_PREFIX)]
    except KeyError as error:
        raise PlayerInputError("a feature of the result is one the player does not know") from error


def value_of(observed: vision_pb2.ObservedFeature) -> FeatureValue | None:
    kind = observed.WhichOneof("value")
    if kind == "cargo":
        return observed.cargo.present
    if kind not in VALUE_KINDS:
        return None
    contract_enumeration, enumeration, prefix = VALUE_KINDS[kind]
    name = contract_enumeration.Name(getattr(observed, kind)).removeprefix(prefix)
    if name == UNSPECIFIED:
        return None
    try:
        return enumeration[name]
    except KeyError as error:
        raise PlayerInputError("a value of the result is one the player does not know") from error


def comparison_of(comparison: vision_pb2.Comparison, seen: dict[Feature, FeatureValue]) -> PlayerComparison:
    try:
        feature = Feature[vision_pb2.Feature.Name(comparison.feature).removeprefix(FEATURE_PREFIX)]
        outcome = Outcome[vision_pb2.ComparisonOutcome.Name(comparison.outcome).removeprefix(OUTCOME_PREFIX)]
        reason_name = vision_pb2.NotObservedReason.Name(comparison.not_observed_reason).removeprefix(REASON_PREFIX)
        reason = NotObservedReason[reason_name] if reason_name != "UNSPECIFIED" else None
    except KeyError as error:
        raise PlayerInputError("a comparison of the result has a value the player does not know") from error
    confidence = comparison.confidence if comparison.HasField("confidence") else None
    return PlayerComparison(feature, outcome, confidence, reason, seen.get(feature))
