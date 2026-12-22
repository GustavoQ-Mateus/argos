from pathlib import Path
from typing import Any

import pytest
from tests.evaluation.test_validation_scenarios import build, document

from argos.evaluation.adapters.validation_scenarios import (
    EVALUATION,
    VALIDATION,
    ScenarioRefusedError,
    admit_scenarios,
    load_truth,
)
from argos.platform.manifest.model import Manifest

ALLOWED = ("eval01", "eval02")


def evaluation_folder(tmp_path: Path, **options: Any) -> tuple[Path, Manifest]:
    options.setdefault("name", "eval01")
    options.setdefault("manifest_usage", "evaluation")
    options.setdefault("truth", document("eval01", usage="evaluation"))
    return build(tmp_path, **options)


def test_an_evaluation_scenario_of_the_set_is_admitted_with_its_usage(tmp_path: Path) -> None:
    results, manifest = evaluation_folder(tmp_path)

    scenarios = admit_scenarios(["eval01"], results, manifest, ALLOWED, EVALUATION)

    assert [(scenario.name, scenario.usage) for scenario in scenarios] == [("eval01", "evaluation")]


@pytest.mark.parametrize("name", ["val01", "showcase01", "eval21", "eval1", "../eval01", ""])
def test_a_name_that_is_not_an_evaluation_scenario_is_refused(tmp_path: Path, name: str) -> None:
    results, manifest = evaluation_folder(tmp_path)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios([name], results, manifest, ("val01", "showcase01", *ALLOWED), EVALUATION)

    assert caught.value.code == "not_in_the_plan"


def test_an_evaluation_name_is_still_refused_by_the_validation_barrier(tmp_path: Path) -> None:
    results, manifest = evaluation_folder(tmp_path)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios(["eval01"], results, manifest, ALLOWED, VALIDATION)

    assert caught.value.code == "not_in_the_plan"


@pytest.mark.parametrize("usage", ["validation", "showcase", "training"])
def test_a_manifest_with_another_usage_refuses_an_evaluation_name(tmp_path: Path, usage: str) -> None:
    results, manifest = evaluation_folder(tmp_path, manifest_usage=usage)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios(["eval01"], results, manifest, ALLOWED, EVALUATION)

    assert caught.value.code == "usage_is_not_evaluation"


def test_the_ground_truth_of_an_evaluation_scenario_is_read_with_the_evaluation_usage(tmp_path: Path) -> None:
    results, manifest = evaluation_folder(tmp_path)
    scenario = admit_scenarios(["eval01"], results, manifest, ALLOWED, EVALUATION)[0]

    truth = load_truth(scenario)

    assert truth.name == "eval01"


def test_a_ground_truth_that_says_validation_is_refused_for_an_evaluation_scenario(tmp_path: Path) -> None:
    results, manifest = evaluation_folder(tmp_path, truth=document("eval01", usage="validation"))
    scenario = admit_scenarios(["eval01"], results, manifest, ALLOWED, EVALUATION)[0]

    with pytest.raises(ScenarioRefusedError) as caught:
        load_truth(scenario)

    assert caught.value.code == "ground_truth_usage"
