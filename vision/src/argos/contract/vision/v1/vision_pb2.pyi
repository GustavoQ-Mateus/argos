from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class VehicleType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    VEHICLE_TYPE_UNSPECIFIED: _ClassVar[VehicleType]
    VEHICLE_TYPE_CAR: _ClassVar[VehicleType]
    VEHICLE_TYPE_MOTORCYCLE: _ClassVar[VehicleType]
    VEHICLE_TYPE_TRUCK: _ClassVar[VehicleType]
    VEHICLE_TYPE_BUS: _ClassVar[VehicleType]
    VEHICLE_TYPE_VAN: _ClassVar[VehicleType]
    VEHICLE_TYPE_UTILITY: _ClassVar[VehicleType]

class BodyStyle(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BODY_STYLE_UNSPECIFIED: _ClassVar[BodyStyle]
    BODY_STYLE_SUV: _ClassVar[BodyStyle]
    BODY_STYLE_HATCHBACK: _ClassVar[BodyStyle]
    BODY_STYLE_SEDAN: _ClassVar[BodyStyle]
    BODY_STYLE_COUPE: _ClassVar[BodyStyle]
    BODY_STYLE_WAGON: _ClassVar[BodyStyle]

class Color(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COLOR_UNSPECIFIED: _ClassVar[Color]
    COLOR_BLACK: _ClassVar[Color]
    COLOR_WHITE: _ClassVar[Color]
    COLOR_GRAY: _ClassVar[Color]
    COLOR_SILVER: _ClassVar[Color]
    COLOR_RED: _ClassVar[Color]
    COLOR_BLUE: _ClassVar[Color]
    COLOR_GREEN: _ClassVar[Color]
    COLOR_YELLOW: _ClassVar[Color]
    COLOR_ORANGE: _ClassVar[Color]
    COLOR_BROWN: _ClassVar[Color]

class VehicleRegion(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    VEHICLE_REGION_UNSPECIFIED: _ClassVar[VehicleRegion]
    VEHICLE_REGION_ROOF: _ClassVar[VehicleRegion]
    VEHICLE_REGION_FRONT: _ClassVar[VehicleRegion]
    VEHICLE_REGION_REAR: _ClassVar[VehicleRegion]
    VEHICLE_REGION_LEFT_SIDE: _ClassVar[VehicleRegion]
    VEHICLE_REGION_RIGHT_SIDE: _ClassVar[VehicleRegion]
    VEHICLE_REGION_FRONT_LEFT: _ClassVar[VehicleRegion]
    VEHICLE_REGION_FRONT_RIGHT: _ClassVar[VehicleRegion]
    VEHICLE_REGION_REAR_LEFT: _ClassVar[VehicleRegion]
    VEHICLE_REGION_REAR_RIGHT: _ClassVar[VehicleRegion]

class WindowTint(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WINDOW_TINT_UNSPECIFIED: _ClassVar[WindowTint]
    WINDOW_TINT_NONE: _ClassVar[WindowTint]
    WINDOW_TINT_LIGHT: _ClassVar[WindowTint]
    WINDOW_TINT_DARK: _ClassVar[WindowTint]

class VehicleCondition(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    VEHICLE_CONDITION_UNSPECIFIED: _ClassVar[VehicleCondition]
    VEHICLE_CONDITION_DIRTY: _ClassVar[VehicleCondition]
    VEHICLE_CONDITION_WORN: _ClassVar[VehicleCondition]
    VEHICLE_CONDITION_FADED_PAINT: _ClassVar[VehicleCondition]

class Feature(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FEATURE_UNSPECIFIED: _ClassVar[Feature]
    FEATURE_LICENSE_PLATE: _ClassVar[Feature]
    FEATURE_VEHICLE_TYPE: _ClassVar[Feature]
    FEATURE_BODY_STYLE: _ClassVar[Feature]
    FEATURE_MAKE: _ClassVar[Feature]
    FEATURE_MODEL: _ClassVar[Feature]
    FEATURE_COLOR: _ClassVar[Feature]
    FEATURE_DAMAGE: _ClassVar[Feature]
    FEATURE_DEFECT: _ClassVar[Feature]
    FEATURE_PART_ANOMALY: _ClassVar[Feature]
    FEATURE_WHEELS: _ClassVar[Feature]
    FEATURE_WINDOW_TINT: _ClassVar[Feature]
    FEATURE_ACCESSORY: _ClassVar[Feature]
    FEATURE_STICKER: _ClassVar[Feature]
    FEATURE_CARGO: _ClassVar[Feature]
    FEATURE_CONDITION: _ClassVar[Feature]

class ComparisonOutcome(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COMPARISON_OUTCOME_UNSPECIFIED: _ClassVar[ComparisonOutcome]
    COMPARISON_OUTCOME_MATCHED: _ClassVar[ComparisonOutcome]
    COMPARISON_OUTCOME_MISMATCHED: _ClassVar[ComparisonOutcome]
    COMPARISON_OUTCOME_NOT_OBSERVED: _ClassVar[ComparisonOutcome]

class NotObservedReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NOT_OBSERVED_REASON_UNSPECIFIED: _ClassVar[NotObservedReason]
    NOT_OBSERVED_REASON_SMALL_IMAGE: _ClassVar[NotObservedReason]
    NOT_OBSERVED_REASON_PART_OUT_OF_VIEW: _ClassVar[NotObservedReason]
    NOT_OBSERVED_REASON_LOW_CONFIDENCE: _ClassVar[NotObservedReason]
    NOT_OBSERVED_REASON_NOT_SUPPORTED_YET: _ClassVar[NotObservedReason]
VEHICLE_TYPE_UNSPECIFIED: VehicleType
VEHICLE_TYPE_CAR: VehicleType
VEHICLE_TYPE_MOTORCYCLE: VehicleType
VEHICLE_TYPE_TRUCK: VehicleType
VEHICLE_TYPE_BUS: VehicleType
VEHICLE_TYPE_VAN: VehicleType
VEHICLE_TYPE_UTILITY: VehicleType
BODY_STYLE_UNSPECIFIED: BodyStyle
BODY_STYLE_SUV: BodyStyle
BODY_STYLE_HATCHBACK: BodyStyle
BODY_STYLE_SEDAN: BodyStyle
BODY_STYLE_COUPE: BodyStyle
BODY_STYLE_WAGON: BodyStyle
COLOR_UNSPECIFIED: Color
COLOR_BLACK: Color
COLOR_WHITE: Color
COLOR_GRAY: Color
COLOR_SILVER: Color
COLOR_RED: Color
COLOR_BLUE: Color
COLOR_GREEN: Color
COLOR_YELLOW: Color
COLOR_ORANGE: Color
COLOR_BROWN: Color
VEHICLE_REGION_UNSPECIFIED: VehicleRegion
VEHICLE_REGION_ROOF: VehicleRegion
VEHICLE_REGION_FRONT: VehicleRegion
VEHICLE_REGION_REAR: VehicleRegion
VEHICLE_REGION_LEFT_SIDE: VehicleRegion
VEHICLE_REGION_RIGHT_SIDE: VehicleRegion
VEHICLE_REGION_FRONT_LEFT: VehicleRegion
VEHICLE_REGION_FRONT_RIGHT: VehicleRegion
VEHICLE_REGION_REAR_LEFT: VehicleRegion
VEHICLE_REGION_REAR_RIGHT: VehicleRegion
WINDOW_TINT_UNSPECIFIED: WindowTint
WINDOW_TINT_NONE: WindowTint
WINDOW_TINT_LIGHT: WindowTint
WINDOW_TINT_DARK: WindowTint
VEHICLE_CONDITION_UNSPECIFIED: VehicleCondition
VEHICLE_CONDITION_DIRTY: VehicleCondition
VEHICLE_CONDITION_WORN: VehicleCondition
VEHICLE_CONDITION_FADED_PAINT: VehicleCondition
FEATURE_UNSPECIFIED: Feature
FEATURE_LICENSE_PLATE: Feature
FEATURE_VEHICLE_TYPE: Feature
FEATURE_BODY_STYLE: Feature
FEATURE_MAKE: Feature
FEATURE_MODEL: Feature
FEATURE_COLOR: Feature
FEATURE_DAMAGE: Feature
FEATURE_DEFECT: Feature
FEATURE_PART_ANOMALY: Feature
FEATURE_WHEELS: Feature
FEATURE_WINDOW_TINT: Feature
FEATURE_ACCESSORY: Feature
FEATURE_STICKER: Feature
FEATURE_CARGO: Feature
FEATURE_CONDITION: Feature
COMPARISON_OUTCOME_UNSPECIFIED: ComparisonOutcome
COMPARISON_OUTCOME_MATCHED: ComparisonOutcome
COMPARISON_OUTCOME_MISMATCHED: ComparisonOutcome
COMPARISON_OUTCOME_NOT_OBSERVED: ComparisonOutcome
NOT_OBSERVED_REASON_UNSPECIFIED: NotObservedReason
NOT_OBSERVED_REASON_SMALL_IMAGE: NotObservedReason
NOT_OBSERVED_REASON_PART_OUT_OF_VIEW: NotObservedReason
NOT_OBSERVED_REASON_LOW_CONFIDENCE: NotObservedReason
NOT_OBSERVED_REASON_NOT_SUPPORTED_YET: NotObservedReason

class LicensePlate(_message.Message):
    __slots__ = ("characters",)
    CHARACTERS_FIELD_NUMBER: _ClassVar[int]
    characters: str
    def __init__(self, characters: _Optional[str] = ...) -> None: ...

class Damage(_message.Message):
    __slots__ = ("kind", "region")
    KIND_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    kind: str
    region: VehicleRegion
    def __init__(self, kind: _Optional[str] = ..., region: _Optional[_Union[VehicleRegion, str]] = ...) -> None: ...

class Defect(_message.Message):
    __slots__ = ("kind", "region")
    KIND_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    kind: str
    region: VehicleRegion
    def __init__(self, kind: _Optional[str] = ..., region: _Optional[_Union[VehicleRegion, str]] = ...) -> None: ...

class PartAnomaly(_message.Message):
    __slots__ = ("part", "anomaly", "region", "color")
    PART_FIELD_NUMBER: _ClassVar[int]
    ANOMALY_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    COLOR_FIELD_NUMBER: _ClassVar[int]
    part: str
    anomaly: str
    region: VehicleRegion
    color: Color
    def __init__(self, part: _Optional[str] = ..., anomaly: _Optional[str] = ..., region: _Optional[_Union[VehicleRegion, str]] = ..., color: _Optional[_Union[Color, str]] = ...) -> None: ...

class Wheels(_message.Message):
    __slots__ = ("color", "style")
    COLOR_FIELD_NUMBER: _ClassVar[int]
    STYLE_FIELD_NUMBER: _ClassVar[int]
    color: Color
    style: str
    def __init__(self, color: _Optional[_Union[Color, str]] = ..., style: _Optional[str] = ...) -> None: ...

class Accessory(_message.Message):
    __slots__ = ("kind", "region")
    KIND_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    kind: str
    region: VehicleRegion
    def __init__(self, kind: _Optional[str] = ..., region: _Optional[_Union[VehicleRegion, str]] = ...) -> None: ...

class Sticker(_message.Message):
    __slots__ = ("description", "region")
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    REGION_FIELD_NUMBER: _ClassVar[int]
    description: str
    region: VehicleRegion
    def __init__(self, description: _Optional[str] = ..., region: _Optional[_Union[VehicleRegion, str]] = ...) -> None: ...

class Cargo(_message.Message):
    __slots__ = ("region", "present", "kind")
    REGION_FIELD_NUMBER: _ClassVar[int]
    PRESENT_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    region: VehicleRegion
    present: bool
    kind: str
    def __init__(self, region: _Optional[_Union[VehicleRegion, str]] = ..., present: _Optional[bool] = ..., kind: _Optional[str] = ...) -> None: ...

class VehicleDescription(_message.Message):
    __slots__ = ("license_plate", "vehicle_type", "body_style", "make", "model", "color", "damages", "defects", "part_anomalies", "wheels", "window_tint", "accessories", "stickers", "cargo", "conditions")
    LICENSE_PLATE_FIELD_NUMBER: _ClassVar[int]
    VEHICLE_TYPE_FIELD_NUMBER: _ClassVar[int]
    BODY_STYLE_FIELD_NUMBER: _ClassVar[int]
    MAKE_FIELD_NUMBER: _ClassVar[int]
    MODEL_FIELD_NUMBER: _ClassVar[int]
    COLOR_FIELD_NUMBER: _ClassVar[int]
    DAMAGES_FIELD_NUMBER: _ClassVar[int]
    DEFECTS_FIELD_NUMBER: _ClassVar[int]
    PART_ANOMALIES_FIELD_NUMBER: _ClassVar[int]
    WHEELS_FIELD_NUMBER: _ClassVar[int]
    WINDOW_TINT_FIELD_NUMBER: _ClassVar[int]
    ACCESSORIES_FIELD_NUMBER: _ClassVar[int]
    STICKERS_FIELD_NUMBER: _ClassVar[int]
    CARGO_FIELD_NUMBER: _ClassVar[int]
    CONDITIONS_FIELD_NUMBER: _ClassVar[int]
    license_plate: LicensePlate
    vehicle_type: VehicleType
    body_style: BodyStyle
    make: str
    model: str
    color: Color
    damages: _containers.RepeatedCompositeFieldContainer[Damage]
    defects: _containers.RepeatedCompositeFieldContainer[Defect]
    part_anomalies: _containers.RepeatedCompositeFieldContainer[PartAnomaly]
    wheels: Wheels
    window_tint: WindowTint
    accessories: _containers.RepeatedCompositeFieldContainer[Accessory]
    stickers: _containers.RepeatedCompositeFieldContainer[Sticker]
    cargo: Cargo
    conditions: _containers.RepeatedScalarFieldContainer[VehicleCondition]
    def __init__(self, license_plate: _Optional[_Union[LicensePlate, _Mapping]] = ..., vehicle_type: _Optional[_Union[VehicleType, str]] = ..., body_style: _Optional[_Union[BodyStyle, str]] = ..., make: _Optional[str] = ..., model: _Optional[str] = ..., color: _Optional[_Union[Color, str]] = ..., damages: _Optional[_Iterable[_Union[Damage, _Mapping]]] = ..., defects: _Optional[_Iterable[_Union[Defect, _Mapping]]] = ..., part_anomalies: _Optional[_Iterable[_Union[PartAnomaly, _Mapping]]] = ..., wheels: _Optional[_Union[Wheels, _Mapping]] = ..., window_tint: _Optional[_Union[WindowTint, str]] = ..., accessories: _Optional[_Iterable[_Union[Accessory, _Mapping]]] = ..., stickers: _Optional[_Iterable[_Union[Sticker, _Mapping]]] = ..., cargo: _Optional[_Union[Cargo, _Mapping]] = ..., conditions: _Optional[_Iterable[_Union[VehicleCondition, str]]] = ...) -> None: ...

class BoundingBox(_message.Message):
    __slots__ = ("left", "top", "width", "height")
    LEFT_FIELD_NUMBER: _ClassVar[int]
    TOP_FIELD_NUMBER: _ClassVar[int]
    WIDTH_FIELD_NUMBER: _ClassVar[int]
    HEIGHT_FIELD_NUMBER: _ClassVar[int]
    left: float
    top: float
    width: float
    height: float
    def __init__(self, left: _Optional[float] = ..., top: _Optional[float] = ..., width: _Optional[float] = ..., height: _Optional[float] = ...) -> None: ...

class FeatureRegion(_message.Message):
    __slots__ = ("time_seconds", "box", "confidence", "part")
    TIME_SECONDS_FIELD_NUMBER: _ClassVar[int]
    BOX_FIELD_NUMBER: _ClassVar[int]
    CONFIDENCE_FIELD_NUMBER: _ClassVar[int]
    PART_FIELD_NUMBER: _ClassVar[int]
    time_seconds: float
    box: BoundingBox
    confidence: float
    part: str
    def __init__(self, time_seconds: _Optional[float] = ..., box: _Optional[_Union[BoundingBox, _Mapping]] = ..., confidence: _Optional[float] = ..., part: _Optional[str] = ...) -> None: ...

class ObservedFeature(_message.Message):
    __slots__ = ("feature", "vehicle_type", "body_style", "color", "cargo", "text", "confidence", "not_observed_reason", "regions")
    FEATURE_FIELD_NUMBER: _ClassVar[int]
    VEHICLE_TYPE_FIELD_NUMBER: _ClassVar[int]
    BODY_STYLE_FIELD_NUMBER: _ClassVar[int]
    COLOR_FIELD_NUMBER: _ClassVar[int]
    CARGO_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    CONFIDENCE_FIELD_NUMBER: _ClassVar[int]
    NOT_OBSERVED_REASON_FIELD_NUMBER: _ClassVar[int]
    REGIONS_FIELD_NUMBER: _ClassVar[int]
    feature: Feature
    vehicle_type: VehicleType
    body_style: BodyStyle
    color: Color
    cargo: Cargo
    text: str
    confidence: float
    not_observed_reason: NotObservedReason
    regions: _containers.RepeatedCompositeFieldContainer[FeatureRegion]
    def __init__(self, feature: _Optional[_Union[Feature, str]] = ..., vehicle_type: _Optional[_Union[VehicleType, str]] = ..., body_style: _Optional[_Union[BodyStyle, str]] = ..., color: _Optional[_Union[Color, str]] = ..., cargo: _Optional[_Union[Cargo, _Mapping]] = ..., text: _Optional[str] = ..., confidence: _Optional[float] = ..., not_observed_reason: _Optional[_Union[NotObservedReason, str]] = ..., regions: _Optional[_Iterable[_Union[FeatureRegion, _Mapping]]] = ...) -> None: ...

class TrackedBox(_message.Message):
    __slots__ = ("frame_index", "time_seconds", "box", "confidence")
    FRAME_INDEX_FIELD_NUMBER: _ClassVar[int]
    TIME_SECONDS_FIELD_NUMBER: _ClassVar[int]
    BOX_FIELD_NUMBER: _ClassVar[int]
    CONFIDENCE_FIELD_NUMBER: _ClassVar[int]
    frame_index: int
    time_seconds: float
    box: BoundingBox
    confidence: float
    def __init__(self, frame_index: _Optional[int] = ..., time_seconds: _Optional[float] = ..., box: _Optional[_Union[BoundingBox, _Mapping]] = ..., confidence: _Optional[float] = ...) -> None: ...

class Passage(_message.Message):
    __slots__ = ("passage_id", "camera_id", "track_id", "start_seconds", "end_seconds", "boxes", "features")
    PASSAGE_ID_FIELD_NUMBER: _ClassVar[int]
    CAMERA_ID_FIELD_NUMBER: _ClassVar[int]
    TRACK_ID_FIELD_NUMBER: _ClassVar[int]
    START_SECONDS_FIELD_NUMBER: _ClassVar[int]
    END_SECONDS_FIELD_NUMBER: _ClassVar[int]
    BOXES_FIELD_NUMBER: _ClassVar[int]
    FEATURES_FIELD_NUMBER: _ClassVar[int]
    passage_id: str
    camera_id: str
    track_id: str
    start_seconds: float
    end_seconds: float
    boxes: _containers.RepeatedCompositeFieldContainer[TrackedBox]
    features: _containers.RepeatedCompositeFieldContainer[ObservedFeature]
    def __init__(self, passage_id: _Optional[str] = ..., camera_id: _Optional[str] = ..., track_id: _Optional[str] = ..., start_seconds: _Optional[float] = ..., end_seconds: _Optional[float] = ..., boxes: _Optional[_Iterable[_Union[TrackedBox, _Mapping]]] = ..., features: _Optional[_Iterable[_Union[ObservedFeature, _Mapping]]] = ...) -> None: ...

class Comparison(_message.Message):
    __slots__ = ("feature", "outcome", "confidence", "not_observed_reason")
    FEATURE_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    CONFIDENCE_FIELD_NUMBER: _ClassVar[int]
    NOT_OBSERVED_REASON_FIELD_NUMBER: _ClassVar[int]
    feature: Feature
    outcome: ComparisonOutcome
    confidence: float
    not_observed_reason: NotObservedReason
    def __init__(self, feature: _Optional[_Union[Feature, str]] = ..., outcome: _Optional[_Union[ComparisonOutcome, str]] = ..., confidence: _Optional[float] = ..., not_observed_reason: _Optional[_Union[NotObservedReason, str]] = ...) -> None: ...

class Candidate(_message.Message):
    __slots__ = ("passage", "position", "confidence", "comparisons", "similarity")
    PASSAGE_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    CONFIDENCE_FIELD_NUMBER: _ClassVar[int]
    COMPARISONS_FIELD_NUMBER: _ClassVar[int]
    SIMILARITY_FIELD_NUMBER: _ClassVar[int]
    passage: Passage
    position: int
    confidence: float
    comparisons: _containers.RepeatedCompositeFieldContainer[Comparison]
    similarity: float
    def __init__(self, passage: _Optional[_Union[Passage, _Mapping]] = ..., position: _Optional[int] = ..., confidence: _Optional[float] = ..., comparisons: _Optional[_Iterable[_Union[Comparison, _Mapping]]] = ..., similarity: _Optional[float] = ...) -> None: ...

class SearchQuery(_message.Message):
    __slots__ = ("text", "description", "camera_ids", "start_seconds", "end_seconds")
    TEXT_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    CAMERA_IDS_FIELD_NUMBER: _ClassVar[int]
    START_SECONDS_FIELD_NUMBER: _ClassVar[int]
    END_SECONDS_FIELD_NUMBER: _ClassVar[int]
    text: str
    description: VehicleDescription
    camera_ids: _containers.RepeatedScalarFieldContainer[str]
    start_seconds: float
    end_seconds: float
    def __init__(self, text: _Optional[str] = ..., description: _Optional[_Union[VehicleDescription, _Mapping]] = ..., camera_ids: _Optional[_Iterable[str]] = ..., start_seconds: _Optional[float] = ..., end_seconds: _Optional[float] = ...) -> None: ...

class ModelVersion(_message.Message):
    __slots__ = ("name", "version", "sha256")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    SHA256_FIELD_NUMBER: _ClassVar[int]
    name: str
    version: str
    sha256: str
    def __init__(self, name: _Optional[str] = ..., version: _Optional[str] = ..., sha256: _Optional[str] = ...) -> None: ...

class VideoInfo(_message.Message):
    __slots__ = ("camera_id", "path", "frames_per_second", "width", "height", "duration_seconds")
    CAMERA_ID_FIELD_NUMBER: _ClassVar[int]
    PATH_FIELD_NUMBER: _ClassVar[int]
    FRAMES_PER_SECOND_FIELD_NUMBER: _ClassVar[int]
    WIDTH_FIELD_NUMBER: _ClassVar[int]
    HEIGHT_FIELD_NUMBER: _ClassVar[int]
    DURATION_SECONDS_FIELD_NUMBER: _ClassVar[int]
    camera_id: str
    path: str
    frames_per_second: float
    width: int
    height: int
    duration_seconds: float
    def __init__(self, camera_id: _Optional[str] = ..., path: _Optional[str] = ..., frames_per_second: _Optional[float] = ..., width: _Optional[int] = ..., height: _Optional[int] = ..., duration_seconds: _Optional[float] = ...) -> None: ...

class SearchResult(_message.Message):
    __slots__ = ("contract_version", "models", "query", "understood", "unrecognized_text", "videos", "candidates")
    CONTRACT_VERSION_FIELD_NUMBER: _ClassVar[int]
    MODELS_FIELD_NUMBER: _ClassVar[int]
    QUERY_FIELD_NUMBER: _ClassVar[int]
    UNDERSTOOD_FIELD_NUMBER: _ClassVar[int]
    UNRECOGNIZED_TEXT_FIELD_NUMBER: _ClassVar[int]
    VIDEOS_FIELD_NUMBER: _ClassVar[int]
    CANDIDATES_FIELD_NUMBER: _ClassVar[int]
    contract_version: str
    models: _containers.RepeatedCompositeFieldContainer[ModelVersion]
    query: SearchQuery
    understood: VehicleDescription
    unrecognized_text: _containers.RepeatedScalarFieldContainer[str]
    videos: _containers.RepeatedCompositeFieldContainer[VideoInfo]
    candidates: _containers.RepeatedCompositeFieldContainer[Candidate]
    def __init__(self, contract_version: _Optional[str] = ..., models: _Optional[_Iterable[_Union[ModelVersion, _Mapping]]] = ..., query: _Optional[_Union[SearchQuery, _Mapping]] = ..., understood: _Optional[_Union[VehicleDescription, _Mapping]] = ..., unrecognized_text: _Optional[_Iterable[str]] = ..., videos: _Optional[_Iterable[_Union[VideoInfo, _Mapping]]] = ..., candidates: _Optional[_Iterable[_Union[Candidate, _Mapping]]] = ...) -> None: ...

class SearchRequest(_message.Message):
    __slots__ = ("query",)
    QUERY_FIELD_NUMBER: _ClassVar[int]
    query: SearchQuery
    def __init__(self, query: _Optional[_Union[SearchQuery, _Mapping]] = ...) -> None: ...

class SearchResponse(_message.Message):
    __slots__ = ("result", "cameras_without_index")
    RESULT_FIELD_NUMBER: _ClassVar[int]
    CAMERAS_WITHOUT_INDEX_FIELD_NUMBER: _ClassVar[int]
    result: SearchResult
    cameras_without_index: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, result: _Optional[_Union[SearchResult, _Mapping]] = ..., cameras_without_index: _Optional[_Iterable[str]] = ...) -> None: ...
