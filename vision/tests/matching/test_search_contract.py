from enum import StrEnum

import pytest
from google.protobuf import json_format
from google.protobuf.internal.enum_type_wrapper import EnumTypeWrapper

from argos.contract.vision.v1 import vision_pb2
from argos.matching.adapters.search_contract import (
    CONTRACT_VERSION,
    ModelReference,
    VideoReference,
    result_to_contract,
    result_to_json,
)
from argos.matching.domain.comparison import Outcome
from argos.matching.domain.query import parse_query
from argos.matching.domain.ranking import rank
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    FeatureRegion,
    NotObservedReason,
    ObservedFeature,
    Passage,
    TrackedBox,
    VehicleType,
)

PASSAGE = Passage(
    "camera-0/7",
    "camera-0",
    "7",
    2.0,
    6.5,
    (TrackedBox(20, 2.0, BoundingBox(10, 20, 300, 180), 0.93),),
    (
        ObservedFeature.observed(Feature.VEHICLE_TYPE, VehicleType.CAR, 0.95),
        ObservedFeature.observed(Feature.BODY_STYLE, BodyStyle.SUV, 0.9),
        ObservedFeature.observed(Feature.COLOR, Color.GRAY, 0.8),
        ObservedFeature.not_observed(Feature.CARGO, NotObservedReason.PART_OUT_OF_VIEW),
    ),
)
VIDEO = VideoReference("camera-0", "scenarios/showcase/camera-0.webm", 30.0, 1920, 1080, 45.0)
MODEL = ModelReference("siglip2", "3f9f96cb", "a" * 64)


def search_json(text: str) -> str:
    parsed = parse_query(text)
    candidates = rank(parsed.requested, [PASSAGE], {PASSAGE.passage_id: 0.42})
    return result_to_json(result_to_contract(parsed, candidates, [VIDEO], [MODEL]))


def read(text: str) -> vision_pb2.SearchResult:
    return json_format.Parse(search_json(text), vision_pb2.SearchResult())


def test_the_search_json_is_valid_against_the_contract_and_keeps_what_was_found() -> None:
    result = read("SUV cinza com caixa no teto e faixa esportiva")

    assert result.contract_version == CONTRACT_VERSION
    assert [model.name for model in result.models] == ["siglip2"]
    assert result.videos[0].path == "scenarios/showcase/camera-0.webm"
    assert result.understood.body_style == vision_pb2.BODY_STYLE_SUV
    assert result.understood.color == vision_pb2.COLOR_GRAY
    assert result.understood.cargo.present
    assert not result.understood.HasField("vehicle_type")
    assert list(result.unrecognized_text) == ["faixa esportiva"]
    candidate = result.candidates[0]
    assert candidate.position == 1
    assert candidate.similarity == pytest.approx(0.42)
    assert candidate.passage.track_id == "7"
    assert candidate.passage.boxes[0].frame_index == 20
    assert candidate.passage.boxes[0].box.width == 300
    assert [(c.feature, c.outcome) for c in candidate.comparisons] == [
        (vision_pb2.FEATURE_BODY_STYLE, vision_pb2.COMPARISON_OUTCOME_MATCHED),
        (vision_pb2.FEATURE_COLOR, vision_pb2.COMPARISON_OUTCOME_MATCHED),
        (vision_pb2.FEATURE_CARGO, vision_pb2.COMPARISON_OUTCOME_NOT_OBSERVED),
    ]
    assert candidate.comparisons[2].not_observed_reason == vision_pb2.NOT_OBSERVED_REASON_PART_OUT_OF_VIEW


def test_boxes_and_regions_are_written_in_pixels_of_the_whole_frame() -> None:
    wheel = FeatureRegion(2.0, BoundingBox(630, 540, 60, 60), 0.7, "front left wheel")
    passage = Passage(
        "p",
        "camera-0",
        "7",
        2.0,
        2.0,
        (TrackedBox(20, 2.0, BoundingBox(600, 400, 300, 200), 0.9),),
        (ObservedFeature(Feature.COLOR, Color.GRAY, 0.8, None, (wheel,)),),
    )
    parsed = parse_query("SUV")

    result = result_to_contract(parsed, rank(parsed.requested, [passage]), [VIDEO], [MODEL])

    written = result.candidates[0].passage
    vehicle = written.boxes[0].box
    region = written.features[0].regions[0].box
    assert (vehicle.left, vehicle.top, vehicle.width, vehicle.height) == (600, 400, 300, 200)
    assert (region.left, region.top, region.width, region.height) == (630, 540, 60, 60)
    assert vehicle.left + vehicle.width <= result.videos[0].width


def test_a_feature_of_the_passage_has_no_region_and_is_still_observed() -> None:
    features = {feature.feature: feature for feature in read("SUV").candidates[0].passage.features}

    color = features[vision_pb2.FEATURE_COLOR]
    cargo = features[vision_pb2.FEATURE_CARGO]

    assert list(color.regions) == []
    assert color.not_observed_reason == vision_pb2.NOT_OBSERVED_REASON_UNSPECIFIED
    assert cargo.WhichOneof("value") is None


def test_a_search_with_a_plate_answers_not_supported_yet_and_never_writes_the_plate() -> None:
    text = search_json("carro cinza placa SIM0A00")
    result = json_format.Parse(text, vision_pb2.SearchResult())

    plate = [c for c in result.candidates[0].comparisons if c.feature == vision_pb2.FEATURE_LICENSE_PLATE]

    assert plate[0].not_observed_reason == vision_pb2.NOT_OBSERVED_REASON_NOT_SUPPORTED_YET
    assert "SIM0A00" not in text
    assert result.understood.license_plate.characters == "*******"


def test_a_search_with_a_damage_answers_not_supported_yet() -> None:
    result = read("carro cinza amassado")

    damage = [c for c in result.candidates[0].comparisons if c.feature == vision_pb2.FEATURE_DAMAGE]

    assert damage[0].outcome == vision_pb2.COMPARISON_OUTCOME_NOT_OBSERVED
    assert damage[0].not_observed_reason == vision_pb2.NOT_OBSERVED_REASON_NOT_SUPPORTED_YET


@pytest.mark.parametrize(
    ("domain", "wrapper", "prefix"),
    [
        (VehicleType, vision_pb2.VehicleType, "VEHICLE_TYPE"),
        (BodyStyle, vision_pb2.BodyStyle, "BODY_STYLE"),
        (Color, vision_pb2.Color, "COLOR"),
        (Feature, vision_pb2.Feature, "FEATURE"),
        (NotObservedReason, vision_pb2.NotObservedReason, "NOT_OBSERVED_REASON"),
        (Outcome, vision_pb2.ComparisonOutcome, "COMPARISON_OUTCOME"),
    ],
)
def test_the_domain_and_the_contract_list_the_same_values(
    domain: type[StrEnum], wrapper: EnumTypeWrapper, prefix: str
) -> None:
    contract_names = set(wrapper.keys()) - {f"{prefix}_UNSPECIFIED"}

    assert contract_names == {f"{prefix}_{member.name}" for member in domain}
