import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import pytest

from argos.evaluation.domain.planner import plan_scenario
from argos.evaluation.domain.scenario import ScenarioError, Usage, Weather, load_definition
from argos.evaluation.domain.views import SAMPLE_VARIANTS

DEFINITIONS = sorted((Path(__file__).resolve().parents[3] / "scenarios").glob("*.json"))
SEED_STEP_AFTER_A_REJECTED_GENERATION = 10_000
PLANS_DIGEST = "7fe0651cf4b6509b9cbfaf238b6b83ec7b39e1db9f6c58b19e5d510490f01cfc"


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


def test_no_seed_can_be_shared_by_two_groups_even_after_it_is_swapped() -> None:
    definitions = [load_definition(path) for path in DEFINITIONS]
    seeds_by_group: dict[Usage, set[int]] = {usage: set() for usage in Usage}
    for definition in definitions:
        seeds_by_group[definition.usage].add(definition.seed % SEED_STEP_AFTER_A_REJECTED_GENERATION)
    seeds_by_group[Usage.SHOWCASE] |= {variant.seed for variant in SAMPLE_VARIANTS}

    groups = list(seeds_by_group.values())
    together = {seed for group in groups for seed in group}
    assert sum(len(group) for group in groups) == len(together)
    measured = [definition for definition in definitions if definition.usage != Usage.SHOWCASE]
    assert len({definition.seed % SEED_STEP_AFTER_A_REJECTED_GENERATION for definition in measured}) == len(measured)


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


def test_no_plan_paints_a_vehicle_yellow() -> None:
    plans = [plan_scenario(load_definition(path)) for path in DEFINITIONS]

    assert "yellow" not in json.dumps([asdict(plan) for plan in plans], default=str)


def test_no_change_to_the_generator_redraws_a_scenario_that_is_already_defined() -> None:
    digest = hashlib.sha256()
    for path in DEFINITIONS:
        plan = plan_scenario(load_definition(path))
        digest.update(json.dumps(asdict(plan), default=str, sort_keys=True).encode())

    assert digest.hexdigest() == PLANS_DIGEST
