import json
from collections import defaultdict
from pathlib import Path
from typing import cast

from argos.evaluation.domain.scenario import Usage, load_definition
from argos.platform.manifest.store import read_manifest

VISION_ROOT = Path(__file__).resolve().parents[3]
EVALUATION_SET = VISION_ROOT / "evaluation-set.json"
MANIFEST = VISION_ROOT / "data-manifest.json"
DEFINITIONS = sorted((VISION_ROOT / "scenarios").glob("*.json"))
FILES_PER_SCENARIO = 6


def fixed_set() -> dict[str, object]:
    return cast("dict[str, object]", json.loads(EVALUATION_SET.read_text(encoding="utf-8")))


def fixed_scenarios() -> dict[str, dict[str, str]]:
    return cast("dict[str, dict[str, str]]", fixed_set()["scenarios"])


def test_the_fixed_set_is_exactly_the_evaluation_scenarios_of_the_definitions() -> None:
    evaluation = {
        definition.id for definition in map(load_definition, DEFINITIONS) if definition.usage == Usage.EVALUATION
    }

    assert set(fixed_scenarios()) == evaluation
    assert len(evaluation) == 20


def test_every_file_of_the_fixed_set_has_the_hash_registered_in_the_manifest() -> None:
    registered = {file.path: file for file in read_manifest(MANIFEST).files}

    for scenario, files in fixed_scenarios().items():
        assert len(files) == FILES_PER_SCENARIO
        for path, sha256 in files.items():
            assert registered[path].sha256 == sha256
            assert registered[path].scenario == scenario
            assert registered[path].usage == Usage.EVALUATION


def test_the_manifest_has_no_evaluation_file_outside_the_fixed_set() -> None:
    fixed = {path for files in fixed_scenarios().values() for path in files}

    registered = {file.path for file in read_manifest(MANIFEST).files if file.usage == Usage.EVALUATION}

    assert registered == fixed


def test_no_scenario_appears_in_more_than_one_group() -> None:
    groups: dict[str, set[str]] = defaultdict(set)
    for file in read_manifest(MANIFEST).files:
        if file.scenario is not None and file.usage is not None:
            groups[file.scenario].add(file.usage)
    for definition in map(load_definition, DEFINITIONS):
        groups[definition.id].add(definition.usage.value)

    assert all(len(usages) == 1 for usages in groups.values())
    assert set(fixed_scenarios()).isdisjoint(
        definition.id for definition in map(load_definition, DEFINITIONS) if definition.usage != Usage.EVALUATION
    )


def test_the_fixed_set_names_the_session_that_recorded_it() -> None:
    document = fixed_set()

    assert document["session"] == "session-20261221T235820Z"
    assert document["schema_version"] == "1.0.0"
