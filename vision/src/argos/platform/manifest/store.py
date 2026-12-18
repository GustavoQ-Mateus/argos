import json
from pathlib import Path

from pydantic import ValidationError

from argos.platform.config import REPOSITORY_ROOT
from argos.platform.manifest.errors import ManifestError
from argos.platform.manifest.model import Manifest

DEFAULT_MANIFEST_PATH = REPOSITORY_ROOT / "vision" / "data-manifest.json"
JSON_INDENT = 2


def read_manifest(path: Path = DEFAULT_MANIFEST_PATH) -> Manifest:
    try:
        return Manifest.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as error:
        raise ManifestError("manifest_invalid", f"manifest file is missing or invalid: {path.name}") from error


def write_manifest(manifest: Manifest, path: Path = DEFAULT_MANIFEST_PATH) -> None:
    text = json.dumps(manifest.sorted_document(), indent=JSON_INDENT, sort_keys=True, ensure_ascii=False)
    try:
        path.write_bytes((text + "\n").encode("utf-8"))
    except OSError as error:
        raise ManifestError("manifest_not_writable", f"manifest file cannot be written: {path.name}") from error
