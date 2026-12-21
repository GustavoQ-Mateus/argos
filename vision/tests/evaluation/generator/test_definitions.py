import json
from collections import Counter
from pathlib import Path

import pytest

from argos.evaluation.domain.scenario import ScenarioError, Usage, Weather, load_definition

DEFINITIONS = sorted((Path(__file__).resolve().parents[3] / "scenarios").glob("*.json"))


def document(**changes: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": "val01",
        "usage": "validation",
        "seed": 1,
        "weather": "sunny",
        "duration_seconds": 60,
        "frames_per_second": 10,
    }
    return {**base, **changes}


def test_the_repository_has_the_scenarios_of_the_spec_split_by_weather() -> None:
    definitions = [load_definition(path) for path in DEFINITIONS]

    split = Counter((definition.usage, definition.weather) for definition in definitions)

    assert all(split[Usage.VALIDATION, weather] == 2 for weather in Weather)
    assert all(split[Usage.EVALUATION, weather] == 5 for weather in Weather)
    assert sum(count for (usage, _), count in split.items() if usage == Usage.SHOWCASE) == 1
    assert len(definitions) == 29


def test_no_scenario_and_no_seed_appears_in_two_definitions() -> None:
    definitions = [load_definition(path) for path in DEFINITIONS]

    assert len({definition.id for definition in definitions}) == len(definitions)
    assert len({definition.seed for definition in definitions}) == len(definitions)


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"id": "val-01"}, "lower case"),
        ({"seed": -1}, "negative"),
        ({"frames_per_second": 30}, "10 frames"),
        ({"duration_seconds": 30}, "60 seconds"),
        ({"usage": "showcase"}, "30 frames"),
        ({"usage": "showcase", "frames_per_second": 30, "duration_seconds": 90}, "30 to 60"),
        ({"weather": "snowy"}, "snowy"),
        ({"usage": "training"}, "training"),
        ({"comment": "x"}, "exactly"),
    ],
)
def test_a_definition_outside_the_spec_is_refused(tmp_path: Path, changes: dict[str, object], reason: str) -> None:
    path = tmp_path / f"{document(**changes)['id']}.json"
    path.write_text(json.dumps(document(**changes)), encoding="utf-8")

    with pytest.raises(ScenarioError, match=reason):
        load_definition(path)


def test_the_file_name_is_the_scenario_id(tmp_path: Path) -> None:
    path = tmp_path / "other.json"
    path.write_text(json.dumps(document()), encoding="utf-8")

    with pytest.raises(ScenarioError, match="names must match"):
        load_definition(path)
