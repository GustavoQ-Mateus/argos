from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from argos.platform.experiments.collectors import GIT_COMMIT_PATTERN, SHA256_PATTERN, Collectors

EVALUATION_RUN_TYPE: Final = "evaluation"
RUN_TYPES: Final = ("smoke", "validation", EVALUATION_RUN_TYPE)
Parameter = str | int | float | bool


class MissingRequiredFieldsError(Exception):
    def __init__(self, fields: tuple[str, ...]) -> None:
        self.fields = fields
        super().__init__(f"missing or invalid required fields: {', '.join(fields)}")


@dataclass(frozen=True, slots=True)
class ModelFingerprint:
    name: str
    version: str
    sha256: str


@dataclass(frozen=True, slots=True)
class EvaluationFields:
    models: tuple[ModelFingerprint, ...]
    contract_version: str


@dataclass(frozen=True, slots=True)
class RunMetadata:
    run_type: str
    seed: int
    git_commit: str
    git_dirty: bool
    python_version: str
    libraries: Mapping[str, str]
    gpu: str
    gpu_driver: str
    data_manifest_sha256: str
    parameters: Mapping[str, Parameter]
    evaluation: EvaluationFields | None = None

    @property
    def publishable(self) -> bool:
        return not self.git_dirty


def is_filled(value: str | None) -> bool:
    return value is not None and bool(value.strip())


def build_metadata(
    run_type: str | None,
    seed: int | None,
    parameters: Mapping[str, Parameter] | None,
    collectors: Collectors,
    evaluation: EvaluationFields | None = None,
) -> RunMetadata:
    git_commit = collectors.git_commit()
    git_dirty = collectors.git_dirty()
    python_version = collectors.python_version()
    libraries = collectors.libraries()
    gpu = collectors.gpu()
    gpu_driver = collectors.gpu_driver()
    manifest_sha256 = collectors.manifest_sha256()
    checks = {
        "run_type": run_type in RUN_TYPES,
        "seed": seed is not None and seed >= 0,
        "parameters": bool(parameters),
        "git_commit": git_commit is not None and GIT_COMMIT_PATTERN.fullmatch(git_commit) is not None,
        "git_dirty": git_dirty is not None,
        "python_version": is_filled(python_version),
        "libraries": bool(libraries),
        "gpu": is_filled(gpu),
        "gpu_driver": is_filled(gpu_driver),
        "data_manifest_sha256": manifest_sha256 is not None and SHA256_PATTERN.fullmatch(manifest_sha256) is not None,
    }
    if run_type == EVALUATION_RUN_TYPE:
        checks.update(evaluation_checks(evaluation))
    missing = tuple(field for field, filled in checks.items() if not filled)
    if missing:
        raise MissingRequiredFieldsError(missing)
    return RunMetadata(
        run_type=str(run_type),
        seed=int(str(seed)),
        git_commit=str(git_commit),
        git_dirty=bool(git_dirty),
        python_version=str(python_version),
        libraries=dict(libraries or {}),
        gpu=str(gpu),
        gpu_driver=str(gpu_driver),
        data_manifest_sha256=str(manifest_sha256),
        parameters=dict(parameters or {}),
        evaluation=evaluation if run_type == EVALUATION_RUN_TYPE else None,
    )


def evaluation_checks(evaluation: EvaluationFields | None) -> dict[str, bool]:
    models = evaluation.models if evaluation is not None else ()
    return {
        "models": bool(models)
        and all(
            is_filled(model.name) and is_filled(model.version) and SHA256_PATTERN.fullmatch(model.sha256) is not None
            for model in models
        ),
        "contract_version": evaluation is not None and is_filled(evaluation.contract_version),
    }
