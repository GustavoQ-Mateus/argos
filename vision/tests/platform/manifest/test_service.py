import json
import stat
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from argos.platform.manifest.model import Manifest
from argos.platform.manifest.service import (
    ManifestError,
    NewEntry,
    VerificationProblem,
    add_file,
    verify_manifest,
)
from argos.platform.manifest.store import read_manifest, write_manifest

from .support import contract_errors

FIXED_TIME = datetime(2026, 12, 18, 10, 30, 15, 999999, tzinfo=UTC)
CONTENT_HASH = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"


def entry(**changes: object) -> NewEntry:
    return replace(NewEntry("generated here", "CC-BY-4.0"), **changes)


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "data"
    (directory / "videos").mkdir(parents=True)
    (directory / "videos" / "a.bin").write_bytes(b"hello")
    return directory


@pytest.fixture
def manifest_path(tmp_path: Path) -> Path:
    path = tmp_path / "manifest.json"
    write_manifest(Manifest.empty(), path)
    return path


def register(manifest_path: Path, data_dir: Path, file: Path, new_entry: NewEntry | None = None) -> None:
    add_file(manifest_path, data_dir, file, new_entry or entry(), now=lambda: FIXED_TIME)


def test_add_records_every_required_field_and_passes_the_contract(manifest_path: Path, data_dir: Path) -> None:
    register(manifest_path, data_dir, data_dir / "videos" / "a.bin")

    [recorded] = read_manifest(manifest_path).files
    assert recorded.path == "videos/a.bin"
    assert recorded.sha256 == CONTENT_HASH
    assert recorded.origin == "generated here"
    assert recorded.license == "CC-BY-4.0"
    assert recorded.recorded_at == "2026-12-18T10:30:15Z"
    document = manifest_path.read_text(encoding="utf-8")
    assert not contract_errors(json.loads(document))


def test_add_records_optional_fields(manifest_path: Path, data_dir: Path) -> None:
    new_entry = entry(source_url="https://example.org/a", scenario="town-1", seed=7, usage="training")

    register(manifest_path, data_dir, data_dir / "videos" / "a.bin", new_entry)

    [recorded] = read_manifest(manifest_path).files
    assert (recorded.source_url, recorded.scenario, recorded.seed, recorded.usage) == (
        "https://example.org/a",
        "town-1",
        7,
        "training",
    )


def test_add_refuses_a_file_outside_the_data_folder(manifest_path: Path, data_dir: Path, tmp_path: Path) -> None:
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"x")
    sibling = tmp_path / "data-other"
    sibling.mkdir()
    (sibling / "b.bin").write_bytes(b"x")

    for candidate in (outside, sibling / "b.bin", data_dir / ".." / "outside.bin"):
        with pytest.raises(ManifestError) as error:
            register(manifest_path, data_dir, candidate)
        assert error.value.code == "file_outside_data_dir"

    assert read_manifest(manifest_path).files == ()


def test_add_refuses_missing_file_and_directory(manifest_path: Path, data_dir: Path) -> None:
    for candidate in (data_dir / "missing.bin", data_dir / "videos"):
        with pytest.raises(ManifestError) as error:
            register(manifest_path, data_dir, candidate)
        assert error.value.code == "file_not_found"


def test_add_refuses_a_registered_path_with_different_content(manifest_path: Path, data_dir: Path) -> None:
    file = data_dir / "videos" / "a.bin"
    register(manifest_path, data_dir, file)
    before = manifest_path.read_bytes()
    file.write_bytes(b"changed")

    with pytest.raises(ManifestError) as error:
        register(manifest_path, data_dir, file)

    assert error.value.code == "path_already_registered_with_other_content"
    assert manifest_path.read_bytes() == before


def test_add_with_same_content_twice_keeps_one_entry(manifest_path: Path, data_dir: Path) -> None:
    file = data_dir / "videos" / "a.bin"
    register(manifest_path, data_dir, file)
    before = manifest_path.read_bytes()

    register(manifest_path, data_dir, file)

    assert manifest_path.read_bytes() == before


@pytest.mark.parametrize(
    "changes",
    [
        {"origin": "somewhere else"},
        {"license": "MIT"},
        {"source_url": "https://example.org/other"},
        {"scenario": "town-2", "seed": 1},
        {"scenario": "town-1", "seed": 2, "usage": "training"},
    ],
)
def test_add_refuses_the_same_content_with_other_metadata_and_changes_nothing(
    manifest_path: Path, data_dir: Path, changes: dict[str, object]
) -> None:
    file = data_dir / "videos" / "a.bin"
    first = entry(source_url="https://example.org/a", scenario="town-1", seed=1, usage="evaluation")
    register(manifest_path, data_dir, file, first)
    before = manifest_path.read_bytes()

    with pytest.raises(ManifestError) as error:
        register(manifest_path, data_dir, file, replace(first, **changes))

    assert error.value.code == "path_already_registered_with_other_metadata"
    assert manifest_path.read_bytes() == before


def test_add_with_everything_equal_is_accepted_and_changes_nothing(manifest_path: Path, data_dir: Path) -> None:
    file = data_dir / "videos" / "a.bin"
    first = entry(source_url="https://example.org/a", scenario="town-1", seed=1, usage="evaluation")
    register(manifest_path, data_dir, file, first)
    before = manifest_path.read_bytes()

    register(manifest_path, data_dir, file, replace(first))

    assert manifest_path.read_bytes() == before


@pytest.mark.parametrize(
    "changes",
    [
        {"origin": ""},
        {"license": "  "},
        {"scenario": "town-1"},
        {"seed": 3},
        {"usage": "training"},
    ],
)
def test_add_refuses_incomplete_or_inconsistent_entries_and_writes_nothing(
    manifest_path: Path, data_dir: Path, changes: dict[str, object]
) -> None:
    before = manifest_path.read_bytes()

    with pytest.raises(ManifestError) as error:
        register(manifest_path, data_dir, data_dir / "videos" / "a.bin", entry(**changes))

    assert error.value.code == "invalid_entry"
    assert manifest_path.read_bytes() == before


def test_verify_passes_when_every_file_matches(manifest_path: Path, data_dir: Path) -> None:
    register(manifest_path, data_dir, data_dir / "videos" / "a.bin")

    assert verify_manifest(read_manifest(manifest_path), data_dir) == []


def test_verify_names_the_file_that_changed_and_the_one_that_is_missing(manifest_path: Path, data_dir: Path) -> None:
    (data_dir / "videos" / "b.bin").write_bytes(b"other")
    register(manifest_path, data_dir, data_dir / "videos" / "a.bin")
    register(manifest_path, data_dir, data_dir / "videos" / "b.bin")
    (data_dir / "videos" / "a.bin").write_bytes(b"changed")
    (data_dir / "videos" / "b.bin").unlink()

    problems = verify_manifest(read_manifest(manifest_path), data_dir)

    assert problems == [
        VerificationProblem("videos/a.bin", "changed"),
        VerificationProblem("videos/b.bin", "missing"),
    ]


def test_verify_of_empty_manifest_passes_even_without_the_data_folder(tmp_path: Path) -> None:
    assert verify_manifest(Manifest.empty(), tmp_path / "absent") == []


def test_invalid_manifest_file_is_reported_as_manifest_error(tmp_path: Path) -> None:
    path = tmp_path / "manifest.json"
    path.write_text('{"files": 3}', encoding="utf-8")

    with pytest.raises(ManifestError) as error:
        read_manifest(path)

    assert error.value.code == "manifest_invalid"


def refuse_to_read(_path: Path) -> str:
    raise PermissionError("locked")


def test_add_reports_an_unreadable_file_with_a_stable_code(
    manifest_path: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("argos.platform.manifest.service.hash_file", refuse_to_read)

    with pytest.raises(ManifestError) as error:
        register(manifest_path, data_dir, data_dir / "videos" / "a.bin")

    assert error.value.code == "file_unreadable"
    assert str(data_dir) not in error.value.message


def test_add_reports_a_manifest_that_cannot_be_written_with_a_stable_code(manifest_path: Path, data_dir: Path) -> None:
    manifest_path.chmod(stat.S_IREAD)

    try:
        with pytest.raises(ManifestError) as error:
            register(manifest_path, data_dir, data_dir / "videos" / "a.bin")
    finally:
        manifest_path.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert error.value.code == "manifest_not_writable"
    assert str(manifest_path.parent) not in error.value.message


def test_verify_reports_an_unreadable_file_as_a_problem(
    manifest_path: Path, data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    register(manifest_path, data_dir, data_dir / "videos" / "a.bin")
    monkeypatch.setattr("argos.platform.manifest.service.hash_file", refuse_to_read)

    problems = verify_manifest(read_manifest(manifest_path), data_dir)

    assert problems == [VerificationProblem("videos/a.bin", "unreadable")]
