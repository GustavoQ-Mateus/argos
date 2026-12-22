from dataclasses import dataclass
from pathlib import Path

from google.protobuf import json_format

from argos.contract.vision.v1 import vision_pb2
from argos.matching.adapters.search_contract import CONTRACT_VERSION
from argos.matching.domain.comparison import Outcome
from argos.vision import BoundingBox, Feature, NotObservedReason, TrackedBox

FEATURE_PREFIX = "FEATURE_"
OUTCOME_PREFIX = "COMPARISON_OUTCOME_"
REASON_PREFIX = "NOT_OBSERVED_REASON_"


class PlayerInputError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class PlayerComparison:
    feature: Feature
    outcome: Outcome
    confidence: float | None
    reason: NotObservedReason | None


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


def load_selection(path: Path, position: int) -> Selection:
    result = read_result(path)
    candidate = next((item for item in result.candidates if item.position == position), None)
    if candidate is None:
        raise PlayerInputError(f"the result has no candidate {position}")
    video = next((item for item in result.videos if item.camera_id == candidate.passage.camera_id), None)
    if video is None:
        raise PlayerInputError(f"the result has no video for the camera {candidate.passage.camera_id}")
    return Selection(
        video.path,
        video.camera_id,
        video.frames_per_second,
        (video.width, video.height),
        candidate.passage.passage_id,
        candidate.position,
        candidate.confidence,
        tuple(tracked_box_of(box) for box in candidate.passage.boxes),
        tuple(comparison_of(comparison) for comparison in candidate.comparisons),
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


def comparison_of(comparison: vision_pb2.Comparison) -> PlayerComparison:
    try:
        feature = Feature[vision_pb2.Feature.Name(comparison.feature).removeprefix(FEATURE_PREFIX)]
        outcome = Outcome[vision_pb2.ComparisonOutcome.Name(comparison.outcome).removeprefix(OUTCOME_PREFIX)]
        reason_name = vision_pb2.NotObservedReason.Name(comparison.not_observed_reason).removeprefix(REASON_PREFIX)
        reason = NotObservedReason[reason_name] if reason_name != "UNSPECIFIED" else None
    except KeyError as error:
        raise PlayerInputError("a comparison of the result has a value the player does not know") from error
    confidence = comparison.confidence if comparison.HasField("confidence") else None
    return PlayerComparison(feature, outcome, confidence, reason)
