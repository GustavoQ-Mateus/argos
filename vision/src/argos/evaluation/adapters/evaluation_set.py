import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ConfigDict, ValidationError

from argos.evaluation.adapters.validation_scenarios import (
    EVALUATION,
    EVALUATION_PATTERN,
    REPORT_FILE,
    SCENARIOS_FOLDER,
    SESSION,
    TRUTH_FILE,
    VIDEO_FILE,
    AdmittedScenario,
    admit_scenarios,
)
from argos.platform.manifest.model import Manifest

SHA256_PATTERN: Final = re.compile(r"[0-9a-f]{64}")
REQUIRED_FILES: Final = (VIDEO_FILE, TRUTH_FILE, REPORT_FILE)
HASH_CHUNK_BYTES: Final = 1 << 20
PARENT_SEGMENT: Final = ".."


class EvaluationSetError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"evaluation set refused: {code}")


@dataclass(frozen=True, slots=True)
class EvaluationSet:
    session: str
    scenarios: Mapping[str, Mapping[str, str]]

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self.scenarios))


class _SetDocument(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    session: str
    scenarios: dict[str, dict[str, str]]


def load_evaluation_set(path: Path) -> EvaluationSet:
    try:
        document = _SetDocument.model_validate(json.loads(path.read_bytes()))
    except (OSError, ValueError, ValidationError) as error:
        raise EvaluationSetError("set_invalid") from error
    if document.session != SESSION:
        raise EvaluationSetError("wrong_session")
    if not document.scenarios:
        raise EvaluationSetError("set_invalid")
    for name, files in document.scenarios.items():
        _check_scenario(name, files)
    return EvaluationSet(document.session, document.scenarios)


def admit_evaluation(
    evaluation_set: EvaluationSet, results_dir: Path, manifest: Manifest
) -> tuple[AdmittedScenario, ...]:
    admitted = admit_scenarios(evaluation_set.names, results_dir, manifest, evaluation_set.names, EVALUATION)
    verify_evaluation_set(evaluation_set, results_dir, manifest)
    return admitted


def verify_evaluation_set(evaluation_set: EvaluationSet, results_dir: Path, manifest: Manifest) -> None:
    if SESSION not in results_dir.resolve().parts:
        raise EvaluationSetError("wrong_session")
    registered = {file.path: file.sha256 for file in manifest.files}
    for files in evaluation_set.scenarios.values():
        if any(registered.get(path) != sha256 for path, sha256 in files.items()):
            raise EvaluationSetError("manifest_disagrees")
    for name, files in evaluation_set.scenarios.items():
        _check_listing(results_dir, name, files)
    for files in evaluation_set.scenarios.values():
        for path, sha256 in files.items():
            if _sha256_of(results_dir / path) != sha256:
                raise EvaluationSetError("hash_mismatch")


def _check_scenario(name: str, files: Mapping[str, str]) -> None:
    if EVALUATION_PATTERN.fullmatch(name) is None:
        raise EvaluationSetError("set_invalid")
    folder = f"{SCENARIOS_FOLDER}/{name}/"
    for path, sha256 in files.items():
        relative = path.removeprefix(folder)
        clean = path.startswith(folder) and PARENT_SEGMENT not in relative.split("/") and "\\" not in path
        if not clean or SHA256_PATTERN.fullmatch(sha256) is None:
            raise EvaluationSetError("set_invalid")
    if any(f"{folder}{required}" not in files for required in REQUIRED_FILES):
        raise EvaluationSetError("set_invalid")


def _check_listing(results_dir: Path, name: str, files: Mapping[str, str]) -> None:
    folder = results_dir / SCENARIOS_FOLDER / name
    present = {file.relative_to(results_dir).as_posix() for file in folder.rglob("*") if file.is_file()}
    if set(files) - present:
        raise EvaluationSetError("file_missing")
    if present - set(files):
        raise EvaluationSetError("file_unexpected")


def _sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(HASH_CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()
