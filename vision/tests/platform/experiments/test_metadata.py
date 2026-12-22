from typing import Any

import pytest

from argos.platform.experiments.metadata import (
    EvaluationFields,
    MissingRequiredFieldsError,
    ModelFingerprint,
    build_metadata,
)

from .support import COMMIT, MANIFEST_HASH, complete_collectors, empty_libraries

PARAMETERS = {"samples": 10}


def build(**overrides: Any) -> Any:
    arguments: dict[str, Any] = {
        "run_type": "smoke",
        "seed": 7,
        "parameters": PARAMETERS,
        "collectors": complete_collectors(),
    }
    arguments.update(overrides)
    return build_metadata(**arguments)


def test_complete_input_builds_every_field() -> None:
    metadata = build()

    assert metadata.run_type == "smoke"
    assert metadata.seed == 7
    assert metadata.git_commit == COMMIT
    assert metadata.git_dirty is False
    assert metadata.python_version == "3.13.1"
    assert metadata.libraries == {"mlflow": "3.18.2", "structlog": "26.1.0"}
    assert metadata.gpu == "none"
    assert metadata.gpu_driver == "none"
    assert metadata.data_manifest_sha256 == MANIFEST_HASH
    assert metadata.parameters == PARAMETERS


MISSING_CASES: list[tuple[str, dict[str, Any]]] = [
    ("run_type", {"run_type": None}),
    ("run_type", {"run_type": ""}),
    ("run_type", {"run_type": "unknown-type"}),
    ("seed", {"seed": None}),
    ("seed", {"seed": -1}),
    ("parameters", {"parameters": None}),
    ("parameters", {"parameters": {}}),
    ("git_commit", {"collectors": complete_collectors(git_commit=lambda: None)}),
    ("git_commit", {"collectors": complete_collectors(git_commit=lambda: "")}),
    ("git_commit", {"collectors": complete_collectors(git_commit=lambda: "not-a-commit")}),
    ("git_dirty", {"collectors": complete_collectors(git_dirty=lambda: None)}),
    ("python_version", {"collectors": complete_collectors(python_version=lambda: None)}),
    ("python_version", {"collectors": complete_collectors(python_version=lambda: "  ")}),
    ("libraries", {"collectors": complete_collectors(libraries=lambda: None)}),
    ("libraries", {"collectors": complete_collectors(libraries=empty_libraries)}),
    ("gpu", {"collectors": complete_collectors(gpu=lambda: None)}),
    ("gpu", {"collectors": complete_collectors(gpu=lambda: "")}),
    ("gpu_driver", {"collectors": complete_collectors(gpu_driver=lambda: None)}),
    ("gpu_driver", {"collectors": complete_collectors(gpu_driver=lambda: "")}),
    ("data_manifest_sha256", {"collectors": complete_collectors(manifest_sha256=lambda: None)}),
    ("data_manifest_sha256", {"collectors": complete_collectors(manifest_sha256=lambda: "abc")}),
]


@pytest.mark.parametrize(("field", "overrides"), MISSING_CASES)
def test_missing_or_invalid_required_field_is_refused_by_name(field: str, overrides: dict[str, Any]) -> None:
    with pytest.raises(MissingRequiredFieldsError) as error:
        build(**overrides)

    assert error.value.fields == (field,)


def test_every_missing_field_is_reported_together() -> None:
    collectors = complete_collectors(git_commit=lambda: None, gpu=lambda: None)

    with pytest.raises(MissingRequiredFieldsError) as error:
        build(seed=None, collectors=collectors)

    assert set(error.value.fields) == {"seed", "git_commit", "gpu"}


def test_duration_is_not_a_field_the_caller_can_supply() -> None:
    with pytest.raises(TypeError):
        build(duration_seconds=1.0)


def test_uncommitted_changes_make_the_run_not_publishable() -> None:
    dirty = build(collectors=complete_collectors(git_dirty=lambda: True))
    clean = build()

    assert dirty.publishable is False
    assert clean.publishable is True


MODEL_HASH = "a" * 64


def evaluation_fields(**changes: Any) -> EvaluationFields:
    values: dict[str, Any] = {
        "models": (ModelFingerprint("rf-detr", "medium", MODEL_HASH), ModelFingerprint("siglip2", "base", MODEL_HASH)),
        "contract_version": "argos.vision.v1",
    }
    values.update(changes)
    return EvaluationFields(**values)


def test_an_evaluation_run_keeps_the_models_and_the_contract_version() -> None:
    fields = evaluation_fields()

    metadata = build(run_type="evaluation", evaluation=fields)

    assert metadata.run_type == "evaluation"
    assert metadata.evaluation == fields


@pytest.mark.parametrize(
    ("missing", "evaluation"),
    [
        (("models", "contract_version"), None),
        (("models",), evaluation_fields(models=())),
        (("models",), evaluation_fields(models=(ModelFingerprint("rf-detr", "medium", "not-a-hash"),))),
        (("models",), evaluation_fields(models=(ModelFingerprint("", "medium", MODEL_HASH),))),
        (("models",), evaluation_fields(models=(ModelFingerprint("rf-detr", " ", MODEL_HASH),))),
        (("contract_version",), evaluation_fields(contract_version="  ")),
    ],
)
def test_an_evaluation_run_without_its_models_or_contract_version_is_refused_by_name(
    missing: tuple[str, ...], evaluation: EvaluationFields | None
) -> None:
    with pytest.raises(MissingRequiredFieldsError) as error:
        build(run_type="evaluation", evaluation=evaluation)

    assert error.value.fields == missing


def test_the_models_and_the_contract_version_are_not_required_of_the_other_run_types() -> None:
    assert build(run_type="validation").evaluation is None
    assert build(run_type="smoke", evaluation=evaluation_fields()).evaluation is None
