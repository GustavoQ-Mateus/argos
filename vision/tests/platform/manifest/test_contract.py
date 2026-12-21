import re
from typing import Any

import pytest
from pydantic import ValidationError

from argos.platform.config import REPOSITORY_ROOT
from argos.platform.manifest.model import Manifest
from argos.platform.manifest.service import verify_manifest

from .support import HASH_A, contract_errors, contract_validator, manifest_dict, valid_file

SESSION_PATH = r"carla-probe/session-\d{8}T\d{6}Z/.+"

ACCEPTED: list[tuple[str, dict[str, Any]]] = [
    ("empty", manifest_dict()),
    ("required fields only", manifest_dict(valid_file())),
    ("with source url", manifest_dict(valid_file(source_url="https://example.org/file"))),
    ("with scenario and seed", manifest_dict(valid_file(scenario="town-1", seed=7))),
    ("with usage", manifest_dict(valid_file(scenario="town-1", seed=0, usage="evaluation"))),
    ("showcase usage", manifest_dict(valid_file(scenario="town-1", seed=0, usage="showcase"))),
    ("fractional seconds", manifest_dict(valid_file(recorded_at="2026-12-18T10:00:00.123456Z"))),
    ("nested path", manifest_dict(valid_file(path="a/b/c.bin"))),
]

REFUSED: list[tuple[str, dict[str, Any]]] = [
    ("unknown top level field", {**manifest_dict(), "extra": 1}),
    ("unknown file field", manifest_dict(valid_file(extra=1))),
    ("wrong version", {"schema_version": "2.0.0", "files": []}),
    ("missing version", {"files": []}),
    ("missing files", {"schema_version": "1.0.0"}),
    ("parent segment", manifest_dict(valid_file(path="../x"))),
    ("inner parent segment", manifest_dict(valid_file(path="a/../x"))),
    ("current segment", manifest_dict(valid_file(path="./x"))),
    ("absolute path", manifest_dict(valid_file(path="/x"))),
    ("backslash", manifest_dict(valid_file(path="a\\b"))),
    ("drive letter", manifest_dict(valid_file(path="C:/x"))),
    ("empty segment", manifest_dict(valid_file(path="a//b"))),
    ("trailing slash", manifest_dict(valid_file(path="a/"))),
    ("empty path", manifest_dict(valid_file(path=""))),
    ("short hash", manifest_dict(valid_file(sha256="abc"))),
    ("uppercase hash", manifest_dict(valid_file(sha256=HASH_A.upper()))),
    ("non hexadecimal hash", manifest_dict(valid_file(sha256="g" * 64))),
    ("empty origin", manifest_dict(valid_file(origin=""))),
    ("blank origin", manifest_dict(valid_file(origin="   "))),
    ("empty license", manifest_dict(valid_file(license=""))),
    ("date without zone", manifest_dict(valid_file(recorded_at="2026-12-18T10:00:00"))),
    ("date with offset", manifest_dict(valid_file(recorded_at="2026-12-18T10:00:00+00:00"))),
    ("date not a date", manifest_dict(valid_file(recorded_at="not a date"))),
    ("scenario without seed", manifest_dict(valid_file(scenario="town-1"))),
    ("seed without scenario", manifest_dict(valid_file(seed=3))),
    ("usage without scenario", manifest_dict(valid_file(usage="training"))),
    ("unknown usage", manifest_dict(valid_file(scenario="town-1", seed=1, usage="testing"))),
    ("negative seed", manifest_dict(valid_file(scenario="town-1", seed=-1))),
    ("fractional seed", manifest_dict(valid_file(scenario="town-1", seed=1.5))),
    ("url without scheme", manifest_dict(valid_file(source_url="example.org"))),
]


def test_contract_file_is_a_valid_json_schema() -> None:
    validator = contract_validator()

    validator.check_schema(validator.schema)  # pyright: ignore[reportUnknownMemberType]


@pytest.mark.parametrize(("name", "content"), ACCEPTED, ids=[name for name, _ in ACCEPTED])
def test_accepted_manifest_passes_contract_and_code(name: str, content: dict[str, Any]) -> None:
    assert not contract_errors(content), name

    Manifest.model_validate(content)


@pytest.mark.parametrize(("name", "content"), REFUSED, ids=[name for name, _ in REFUSED])
def test_refused_manifest_fails_contract_and_code(name: str, content: dict[str, Any]) -> None:
    assert contract_errors(content), name

    with pytest.raises(ValidationError):
        Manifest.model_validate(content)


def test_duplicate_paths_are_refused_by_the_code_only() -> None:
    content = manifest_dict(valid_file(), valid_file(sha256="b" * 64))

    assert not contract_errors(content)
    with pytest.raises(ValidationError, match="duplicate"):
        Manifest.model_validate(content)


def test_versioned_manifest_is_valid_and_names_no_bucket_or_account_in_its_paths() -> None:
    path = REPOSITORY_ROOT / "vision" / "data-manifest.json"

    manifest = Manifest.model_validate_json(path.read_bytes())

    assert all(re.fullmatch(SESSION_PATH, file.path) for file in manifest.files if file.path.startswith("carla-probe/"))


def test_every_file_of_the_versioned_manifest_exists_with_its_hash() -> None:
    path = REPOSITORY_ROOT / "vision" / "data-manifest.json"
    data_dir = REPOSITORY_ROOT / "data"
    manifest = Manifest.model_validate_json(path.read_bytes())
    if manifest.files and not data_dir.is_dir():
        pytest.skip("the data folder is not in this checkout, as in the CI, so the hashes cannot be checked")

    assert verify_manifest(manifest, data_dir) == []


def test_date_outside_the_calendar_is_refused_by_the_code_only() -> None:
    content = manifest_dict(valid_file(recorded_at="2026-13-45T10:00:00Z"))

    assert not contract_errors(content)
    with pytest.raises(ValidationError):
        Manifest.model_validate(content)
