from collections.abc import Callable
from typing import Any

import pytest
from tests.contract.support import EXAMPLE_ROOT, contract_errors, read_json

Change = Callable[[dict[str, Any]], object]


def example() -> dict[str, Any]:
    return read_json(EXAMPLE_ROOT / "camera-network.json")


def first_exit(network: dict[str, Any]) -> dict[str, Any]:
    return network["cameras"][0]["exits"][0]


INVALID_CHANGES: dict[str, Change] = {
    "unknown field": lambda network: network.update(seed=4001),
    "unknown field of a camera": lambda network: network["cameras"][0].update(wanted=True),
    "unknown field of a route": lambda network: first_exit(network)["routes"][0].update(vehicle="v1"),
    "missing required field": lambda network: network["cameras"][0].pop("position_meters"),
    "missing distance": lambda network: first_exit(network)["routes"][0].pop("distance_meters"),
    "negative distance": lambda network: first_exit(network)["routes"][0].update(distance_meters=-1),
    "zero distance": lambda network: first_exit(network)["routes"][0].update(distance_meters=0),
    "region without area": lambda network: first_exit(network)["region"].update(width=0),
    "no camera": lambda network: network.update(cameras=[]),
    "nine cameras": lambda network: network.update(cameras=network["cameras"][:1] * 9),
    "another version": lambda network: network.update(schema_version="2.0.0"),
}


def test_the_example_is_accepted() -> None:
    assert contract_errors("camera-network", example()) == []


@pytest.mark.parametrize("change", INVALID_CHANGES.values(), ids=INVALID_CHANGES.keys())
def test_an_invalid_network_is_refused(change: Change) -> None:
    network = example()

    change(network)

    assert contract_errors("camera-network", network) != []
