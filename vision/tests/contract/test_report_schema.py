import json
from collections.abc import Callable
from typing import Any

import pytest
from google.protobuf import json_format
from tests.contract.support import EXAMPLE_ROOT, contract_errors, read_json, schema

from argos.contract.vision.v1 import vision_pb2

Change = Callable[[dict[str, Any]], object]

DESCRIPTOR_IS_NOT_IN_THE_STUBS: Any = vision_pb2.VehicleDescription
VEHICLE_DESCRIPTION: Any = DESCRIPTOR_IS_NOT_IN_THE_STUBS.DESCRIPTOR


def example() -> dict[str, Any]:
    return read_json(EXAMPLE_ROOT / "report.json")


INVALID_CHANGES: dict[str, Change] = {
    "unknown field": lambda report: report.update(owner="someone"),
    "unknown feature": lambda report: report["description"].update(sunroof=True),
    "missing required field": lambda report: report.pop("time_seconds"),
    "missing description": lambda report: report.pop("description"),
    "only a phrase": lambda report: report.update(description={}),
    "only an empty list": lambda report: report.update(description={"damages": []}),
    "only empty wheels": lambda report: report.update(description={"wheels": {}}),
    "only an empty make": lambda report: report.update(description={"make": "  "}),
    "unspecified color": lambda report: report["description"].update(color="COLOR_UNSPECIFIED"),
    "damage without region": lambda report: report["description"]["damages"][0].pop("region"),
    "cargo without presence": lambda report: report["description"]["cargo"].pop("present"),
    "phrase too long": lambda report: report.update(text="a" * 501),
}


def resolve(node: dict[str, Any], definitions: dict[str, Any]) -> dict[str, Any]:
    reference = node.get("$ref")
    if reference is None:
        return node
    return resolve(definitions[reference.removeprefix("#/$defs/")], definitions)


def assert_mirrors(node: dict[str, Any], message: Any, definitions: dict[str, Any]) -> None:
    properties = resolve(node, definitions)["properties"]
    assert set(properties) == {field.name for field in message.fields}, message.name
    for field in message.fields:
        value = resolve(properties[field.name], definitions)
        if field.is_repeated:
            value = resolve(value["items"], definitions)
        if field.message_type is not None:
            assert_mirrors(value, field.message_type, definitions)
        elif field.enum_type is not None:
            assert value["enum"] == [item.name for item in field.enum_type.values if item.number != 0], field.name


def test_the_example_is_accepted() -> None:
    assert contract_errors("report", example()) == []


def test_the_description_has_every_name_of_the_vehicle_description_of_the_vision_contract() -> None:
    definitions = schema("report")["$defs"]

    assert_mirrors(definitions["vehicle_description"], VEHICLE_DESCRIPTION, definitions)


def test_the_example_description_fills_every_feature_and_is_read_by_the_vision_contract() -> None:
    description = example()["description"]

    read = json_format.Parse(json.dumps(description), vision_pb2.VehicleDescription())

    written = json_format.MessageToJson(read, preserving_proto_field_name=True)
    assert json.loads(written) == description
    assert set(description) == {field.name for field in VEHICLE_DESCRIPTION.fields}


@pytest.mark.parametrize("change", INVALID_CHANGES.values(), ids=INVALID_CHANGES.keys())
def test_an_invalid_report_is_refused(change: Change) -> None:
    report = example()

    change(report)

    assert contract_errors("report", report) != []
