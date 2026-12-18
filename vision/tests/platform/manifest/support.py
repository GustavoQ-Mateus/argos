import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from argos.platform.config import REPOSITORY_ROOT

SCHEMA_PATH = REPOSITORY_ROOT / "docs" / "contratos" / "data-manifest.schema.json"
HASH_A = "a" * 64
HASH_B = "b" * 64


def contract_validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


def contract_errors(content: dict[str, Any]) -> list[str]:
    validator = contract_validator()
    return [error.message for error in validator.iter_errors(content)]  # pyright: ignore[reportUnknownMemberType]


def valid_file(**changes: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "path": "videos/a.mp4",
        "sha256": HASH_A,
        "origin": "generated here",
        "license": "CC-BY-4.0",
        "recorded_at": "2026-12-18T10:00:00Z",
    }
    entry.update(changes)
    return entry


def manifest_dict(*files: dict[str, Any]) -> dict[str, Any]:
    return {"schema_version": "1.0.0", "files": list(files)}


def write_json(path: Path, content: dict[str, Any]) -> None:
    path.write_text(json.dumps(content), encoding="utf-8")
