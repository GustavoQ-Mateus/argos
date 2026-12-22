import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, cast

from argos.platform.experiments.metadata import ModelFingerprint
from argos.vision import ModelVersion
from argos.vision.adapters.limits_file import LimitsError, ResolvedLimits, resolve_limits

VALIDATED_STATUS: Final = "validated"
MODEL_KEYS: Final = ("detector_size", "detector_precision", "tracker", "siglip_precision")
SUMMARY_PATTERN: Final = "evaluation-*.json"


class FrozenInputsError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class FrozenLimits:
    resolved: ResolvedLimits
    detector_size: str
    detector_precision: str
    tracker: str
    siglip_precision: str
    phrases: Mapping[str, tuple[str, ...]]
    sha256: str


def load_frozen_limits(path: Path) -> FrozenLimits:
    try:
        content = path.read_bytes()
    except OSError as error:
        raise FrozenInputsError("limits_missing", f"{path.name} could not be read") from error
    document = _document_of(content, path.name)
    if document.get("status") != VALIDATED_STATUS:
        raise FrozenInputsError("limits_not_validated", f"{path.name} is not a validated limits file")
    models = _models_of(document, path.name)
    tracker = str(models["tracker"])
    try:
        resolved = resolve_limits(path, tracker, [])
    except LimitsError as error:
        raise FrozenInputsError("limits_invalid", str(error)) from error
    return FrozenLimits(
        resolved,
        str(models["detector_size"]),
        str(models["detector_precision"]),
        tracker,
        str(models["siglip_precision"]),
        _phrases_of(models, path.name),
        hashlib.sha256(content).hexdigest(),
    )


def fingerprints_of(models: Sequence[ModelVersion]) -> tuple[ModelFingerprint, ...]:
    fingerprints: list[ModelFingerprint] = []
    for model in models:
        if model.sha256 is None:
            raise FrozenInputsError("model_without_hash", f"the model {model.name} has no sha256 to record")
        fingerprints.append(ModelFingerprint(model.name, model.version, model.sha256))
    return tuple(fingerprints)


def check_lock(public_folder: Path, limits_sha256: str, git_commit: str, new_spec_version: bool) -> None:
    if new_spec_version or not public_folder.is_dir():
        return
    for path in sorted(public_folder.glob(SUMMARY_PATTERN)):
        document = _summary_of(path)
        if document["inputs"]["limits_sha256"] != limits_sha256:
            raise FrozenInputsError("limits_changed_after_evaluation", f"the limits differ from {path.name}")
        if document["run"]["git_commit"] != git_commit:
            raise FrozenInputsError("commit_changed_after_evaluation", f"the commit differs from {path.name}")


def _document_of(content: bytes, name: str) -> dict[str, Any]:
    try:
        document = json.loads(content)
    except json.JSONDecodeError as error:
        raise FrozenInputsError("limits_invalid", f"{name} could not be read as JSON") from error
    if not isinstance(document, dict):
        raise FrozenInputsError("limits_invalid", f"{name} must hold an object")
    return cast(dict[str, Any], document)


def _models_of(document: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    models = document.get("models")
    if not isinstance(models, dict) or any(key not in models for key in MODEL_KEYS):
        raise FrozenInputsError("limits_invalid", f"{name} has no chosen models")
    return cast(Mapping[str, Any], models)


def _phrases_of(models: Mapping[str, Any], name: str) -> dict[str, tuple[str, ...]]:
    phrases = models.get("phrases")
    if not isinstance(phrases, dict):
        raise FrozenInputsError("limits_invalid", f"{name} has no chosen phrases")
    return {
        str(feature): tuple(str(item) for item in values) for feature, values in cast(dict[str, Any], phrases).items()
    }


def _summary_of(path: Path) -> dict[str, Any]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        document["inputs"]["limits_sha256"]
        document["run"]["git_commit"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as error:
        raise FrozenInputsError("summary_unreadable", f"{path.name} could not be read") from error
    return cast(dict[str, Any], document)
