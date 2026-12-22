from collections.abc import Sequence
from dataclasses import dataclass

from google.protobuf import json_format

from argos.contract.vision.v1 import vision_pb2
from argos.matching.domain.comparison import Comparison
from argos.matching.domain.query import ParsedQuery, RequestedFeatures
from argos.matching.domain.ranking import Candidate
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    FeatureRegion,
    ObservedFeature,
    Passage,
    TrackedBox,
    VehicleType,
)

CONTRACT_VERSION = "argos.vision.v1"


@dataclass(frozen=True, slots=True)
class VideoReference:
    camera_id: str
    path: str
    frames_per_second: float
    width: int
    height: int
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class ModelReference:
    name: str
    version: str
    sha256: str


def result_to_contract(
    parsed: ParsedQuery,
    candidates: Sequence[Candidate],
    videos: Sequence[VideoReference],
    models: Sequence[ModelReference],
) -> vision_pb2.SearchResult:
    return vision_pb2.SearchResult(
        contract_version=CONTRACT_VERSION,
        models=[vision_pb2.ModelVersion(name=m.name, version=m.version, sha256=m.sha256) for m in models],
        query=vision_pb2.SearchQuery(text=parsed.masked_text),
        understood=description_to_contract(parsed.requested),
        unrecognized_text=list(parsed.unrecognized),
        videos=[video_to_contract(video) for video in videos],
        candidates=[candidate_to_contract(candidate) for candidate in candidates],
    )


def result_to_json(result: vision_pb2.SearchResult) -> str:
    return json_format.MessageToJson(result, preserving_proto_field_name=True, indent=2, ensure_ascii=False)


def description_to_contract(requested: RequestedFeatures) -> vision_pb2.VehicleDescription:
    plate = requested.license_plate
    return vision_pb2.VehicleDescription(
        license_plate=vision_pb2.LicensePlate(characters=plate.masked) if plate else None,
        vehicle_type=f"VEHICLE_TYPE_{requested.vehicle_type.name}" if requested.vehicle_type else None,
        body_style=f"BODY_STYLE_{requested.body_style.name}" if requested.body_style else None,
        color=f"COLOR_{requested.color.name}" if requested.color else None,
        cargo=roof_cargo(requested.roof_cargo) if requested.roof_cargo is not None else None,
    )


def roof_cargo(present: bool) -> vision_pb2.Cargo:
    return vision_pb2.Cargo(region="VEHICLE_REGION_ROOF", present=present)


def video_to_contract(video: VideoReference) -> vision_pb2.VideoInfo:
    return vision_pb2.VideoInfo(
        camera_id=video.camera_id,
        path=video.path,
        frames_per_second=video.frames_per_second,
        width=video.width,
        height=video.height,
        duration_seconds=video.duration_seconds,
    )


def candidate_to_contract(candidate: Candidate) -> vision_pb2.Candidate:
    return vision_pb2.Candidate(
        passage=passage_to_contract(candidate.passage),
        position=candidate.position,
        confidence=candidate.confidence,
        comparisons=[comparison_to_contract(comparison) for comparison in candidate.comparisons],
        similarity=candidate.similarity,
    )


def comparison_to_contract(comparison: Comparison) -> vision_pb2.Comparison:
    reason = comparison.not_observed_reason
    return vision_pb2.Comparison(
        feature=f"FEATURE_{comparison.feature.name}",
        outcome=f"COMPARISON_OUTCOME_{comparison.outcome.name}",
        confidence=comparison.confidence,
        not_observed_reason=f"NOT_OBSERVED_REASON_{reason.name}" if reason else None,
    )


def passage_to_contract(passage: Passage) -> vision_pb2.Passage:
    return vision_pb2.Passage(
        passage_id=passage.passage_id,
        camera_id=passage.camera_id,
        track_id=passage.track_id,
        start_seconds=passage.start_seconds,
        end_seconds=passage.end_seconds,
        boxes=[tracked_box_to_contract(box) for box in passage.boxes],
        features=[feature_to_contract(feature) for feature in passage.features],
    )


def box_to_contract(box: BoundingBox) -> vision_pb2.BoundingBox:
    return vision_pb2.BoundingBox(left=box.left, top=box.top, width=box.width, height=box.height)


def tracked_box_to_contract(tracked: TrackedBox) -> vision_pb2.TrackedBox:
    return vision_pb2.TrackedBox(
        frame_index=tracked.frame_index,
        time_seconds=tracked.time_seconds,
        box=box_to_contract(tracked.box),
        confidence=tracked.confidence,
    )


def region_to_contract(region: FeatureRegion) -> vision_pb2.FeatureRegion:
    return vision_pb2.FeatureRegion(
        time_seconds=region.time_seconds,
        box=box_to_contract(region.box),
        confidence=region.confidence,
        part=region.part,
    )


def feature_to_contract(observed: ObservedFeature) -> vision_pb2.ObservedFeature:
    reason = observed.not_observed_reason
    value = observed.value
    return vision_pb2.ObservedFeature(
        feature=f"FEATURE_{observed.feature.name}",
        vehicle_type=f"VEHICLE_TYPE_{value.name}" if isinstance(value, VehicleType) else None,
        body_style=f"BODY_STYLE_{value.name}" if isinstance(value, BodyStyle) else None,
        color=f"COLOR_{value.name}" if isinstance(value, Color) else None,
        cargo=roof_cargo(value) if isinstance(value, bool) else None,
        text=value if type(value) is str else None,
        confidence=observed.confidence,
        not_observed_reason=f"NOT_OBSERVED_REASON_{reason.name}" if reason else None,
        regions=[region_to_contract(region) for region in observed.regions],
    )
