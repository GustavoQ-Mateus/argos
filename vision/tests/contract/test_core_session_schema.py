import json
from collections.abc import Callable
from typing import Any

import pytest
from google.protobuf.internal.enum_type_wrapper import EnumTypeWrapper
from tests.contract.support import EXAMPLE_ROOT, contract_errors, schema

from argos.contract.vision.v1 import vision_pb2

Change = Callable[[dict[str, Any]], object]

COMMANDS = {"confirm", "dismiss", "undo_confirmation", "remove_passage", "advance_clock", "close"}
EVENTS = {
    "candidates",
    "trajectory",
    "prediction",
    "no_new_passages",
    "vision_unavailable",
    "vision_error",
    "rejected",
    "closed",
}


def example() -> list[dict[str, Any]]:
    lines = (EXAMPLE_ROOT / "core-session.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def message_of(kind: str) -> dict[str, Any]:
    messages = [message for message in example() if message["type"] == kind]
    return next((message for message in messages if message.get("candidates")), messages[0])


def nothing_reachable() -> dict[str, Any]:
    return example()[0]


def first_candidate(message: dict[str, Any]) -> dict[str, Any]:
    return message["candidates"][0]


INVALID_CHANGES: dict[str, tuple[str, Change]] = {
    "unknown type": ("close", lambda message: message.update(type="reopen")),
    "unknown field": ("close", lambda message: message.update(reason="done")),
    "missing time": ("close", lambda message: message.pop("time_seconds")),
    "missing passage": ("confirm", lambda message: message.pop("passage_id")),
    "plate in a candidate": ("candidates", lambda message: first_candidate(message).update(license_plate="x")),
    "value in a comparison": (
        "candidates",
        lambda message: first_candidate(message)["comparisons"][0].update(color="COLOR_GRAY"),
    ),
    "six candidates": ("candidates", lambda message: message.update(candidates=message["candidates"][:1] * 6)),
    "searched without window": ("candidates", lambda message: message.pop("window")),
    "candidates without searched camera": (
        "candidates",
        lambda message: message.update(cameras_searched=[], cameras_not_searched=["core01-cam01"]),
    ),
    "not observed without reason": (
        "candidates",
        lambda message: first_candidate(message)["comparisons"][0].update(outcome="COMPARISON_OUTCOME_NOT_OBSERVED"),
    ),
    "confidence above one": ("candidates", lambda message: first_candidate(message).update(confidence=1.5)),
    "empty trajectory": ("trajectory", lambda message: message.update(passages=[])),
    "no predicted camera": ("prediction", lambda message: message.update(cameras=[])),
    "three predicted cameras": ("prediction", lambda message: message.update(cameras=message["cameras"][:1] * 3)),
    "prediction without confidence": ("prediction", lambda message: message["cameras"][0].pop("confidence")),
    "unknown rejection code": ("rejected", lambda message: message.update(code="not_allowed")),
    "unknown vision error code": ("vision_error", lambda message: message.update(code="unreachable")),
    "unknown decision": ("closed", lambda message: message["decisions"][0].update(type="advance_clock")),
}


def test_every_line_of_the_example_is_accepted() -> None:
    refused = [message for message in example() if contract_errors("core-session", message)]

    assert refused == []


def test_the_example_has_every_type_of_message() -> None:
    assert {message["type"] for message in example()} == COMMANDS | EVENTS


@pytest.mark.parametrize(("direction", "types"), [("command", COMMANDS), ("event", EVENTS)])
def test_each_direction_has_its_own_messages(direction: str, types: set[str]) -> None:
    definitions = schema("core-session")["$defs"]

    references = [option["$ref"].removeprefix("#/$defs/") for option in definitions[direction]["oneOf"]]

    assert {definitions[name]["properties"]["type"]["const"] for name in references} == types


@pytest.mark.parametrize(
    ("field", "wrapper"),
    [
        ("feature", vision_pb2.Feature),
        ("outcome", vision_pb2.ComparisonOutcome),
        ("not_observed_reason", vision_pb2.NotObservedReason),
    ],
)
def test_a_comparison_has_the_names_of_the_vision_contract(field: str, wrapper: EnumTypeWrapper) -> None:
    names = schema("core-session")["$defs"]["comparison"]["properties"][field]["enum"]

    assert set(names) == {name for name in set(wrapper.keys()) if not name.endswith("_UNSPECIFIED")}


def test_no_reachable_camera_has_no_window() -> None:
    message = nothing_reachable()
    message["window"] = {"start_seconds": 0, "end_seconds": 12}

    assert contract_errors("core-session", message) != []


def test_reachable_cameras_without_an_index_still_have_a_window() -> None:
    message = nothing_reachable()
    message["cameras_not_searched"] = ["core01-cam01"]
    without_window = contract_errors("core-session", message)
    message["window"] = {"start_seconds": 0, "end_seconds": 12}

    assert without_window != []
    assert contract_errors("core-session", message) == []


@pytest.mark.parametrize(("kind", "change"), INVALID_CHANGES.values(), ids=INVALID_CHANGES.keys())
def test_an_invalid_message_is_refused(kind: str, change: Change) -> None:
    message = message_of(kind)

    change(message)

    assert contract_errors("core-session", message) != []
