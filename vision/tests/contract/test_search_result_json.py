import pytest
from google.protobuf import json_format

from argos.contract.vision.v1 import vision_pb2


def observed_color(regions: list[vision_pb2.FeatureRegion] | None = None) -> vision_pb2.ObservedFeature:
    return vision_pb2.ObservedFeature(
        feature=vision_pb2.FEATURE_COLOR,
        color=vision_pb2.COLOR_GRAY,
        confidence=0.9,
        regions=regions or [],
    )


def result_with(feature: vision_pb2.ObservedFeature) -> vision_pb2.SearchResult:
    passage = vision_pb2.Passage(passage_id="p1", camera_id="c1", track_id="t1", features=[feature])
    return vision_pb2.SearchResult(
        contract_version="argos.vision.v1",
        candidates=[vision_pb2.Candidate(passage=passage, position=1, confidence=0.8)],
    )


def read_back(result: vision_pb2.SearchResult) -> vision_pb2.ObservedFeature:
    text = json_format.MessageToJson(result, preserving_proto_field_name=True)
    parsed = json_format.Parse(text, vision_pb2.SearchResult())
    return parsed.candidates[0].passage.features[0]


def test_result_without_regions_is_valid_and_still_means_observed() -> None:
    feature = read_back(result_with(observed_color()))

    assert list(feature.regions) == []
    assert feature.not_observed_reason == vision_pb2.NOT_OBSERVED_REASON_UNSPECIFIED
    assert feature.WhichOneof("value") == "color"


def test_result_with_a_region_keeps_its_instant_box_confidence_and_part() -> None:
    region = vision_pb2.FeatureRegion(
        time_seconds=1.5,
        box=vision_pb2.BoundingBox(left=1, top=2, width=3, height=4),
        confidence=0.7,
        part="front left wheel",
    )

    feature = read_back(result_with(observed_color([region])))

    assert list(feature.regions) == [region]


def test_not_observed_feature_carries_its_reason_and_no_value() -> None:
    feature = vision_pb2.ObservedFeature(
        feature=vision_pb2.FEATURE_CARGO,
        not_observed_reason=vision_pb2.NOT_OBSERVED_REASON_PART_OUT_OF_VIEW,
    )

    parsed = read_back(result_with(feature))

    assert parsed.WhichOneof("value") is None
    assert parsed.not_observed_reason == vision_pb2.NOT_OBSERVED_REASON_PART_OUT_OF_VIEW


def test_json_with_a_field_outside_the_contract_is_refused() -> None:
    with pytest.raises(json_format.ParseError):
        json_format.Parse('{"contract_version": "x", "extra": 1}', vision_pb2.SearchResult())
