import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError

from argos.platform.manifest.errors import ManifestError
from argos.platform.manifest.model import Manifest, ManifestFile, Usage
from argos.platform.manifest.store import read_manifest, write_manifest

HASH_CHUNK_BYTES = 1024 * 1024
__all__ = [
    "ManifestError",
    "NewEntry",
    "VerificationProblem",
    "add_file",
    "forget_folder",
    "hash_file",
    "verify_manifest",
]


@dataclass(frozen=True, slots=True)
class NewEntry:
    origin: str
    license: str
    source_url: str | None = None
    scenario: str | None = None
    seed: int | None = None
    usage: Usage | None = None


@dataclass(frozen=True, slots=True)
class VerificationProblem:
    path: str
    kind: str


def hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def relative_data_path(data_dir: Path, file: Path) -> str:
    try:
        relative = file.resolve().relative_to(data_dir.resolve())
    except ValueError as error:
        raise ManifestError("file_outside_data_dir", "the file must be inside the data folder") from error
    if not file.is_file():
        raise ManifestError("file_not_found", f"not a file: {relative.as_posix()}")
    return relative.as_posix()


def read_hash(file: Path, relative_path: str) -> str:
    try:
        return hash_file(file)
    except OSError as error:
        raise ManifestError("file_unreadable", f"cannot read: {relative_path}") from error


def build_entry(path: str, sha256: str, new_entry: NewEntry, now: Callable[[], datetime]) -> ManifestFile:
    recorded_at = now().astimezone(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        return ManifestFile(
            path=path,
            sha256=sha256,
            origin=new_entry.origin,
            license=new_entry.license,
            recorded_at=recorded_at,
            source_url=new_entry.source_url,
            scenario=new_entry.scenario,
            seed=new_entry.seed,
            usage=new_entry.usage,
        )
    except ValidationError as error:
        fields = sorted({str(detail["loc"][0]) if detail["loc"] else "entry" for detail in error.errors()})
        raise ManifestError("invalid_entry", f"invalid or inconsistent fields: {', '.join(fields)}") from error


def add_file(
    manifest_path: Path,
    data_dir: Path,
    file: Path,
    new_entry: NewEntry,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> ManifestFile:
    path = relative_data_path(data_dir, file)
    entry = build_entry(path, read_hash(file, path), new_entry, now)
    manifest = read_manifest(manifest_path)
    existing = next((candidate for candidate in manifest.files if candidate.path == path), None)
    if existing is not None and existing.sha256 != entry.sha256:
        raise ManifestError("path_already_registered_with_other_content", f"already registered: {path}")
    if existing is not None and existing.model_copy(update={"recorded_at": entry.recorded_at}) != entry:
        raise ManifestError("path_already_registered_with_other_metadata", f"already registered: {path}")
    if existing is not None:
        return existing
    write_manifest(manifest.model_copy(update={"files": (*manifest.files, entry)}), manifest_path)
    return entry


def forget_folder(manifest_path: Path, data_dir: Path, folder: Path) -> None:
    prefix = f"{folder.resolve().relative_to(data_dir.resolve()).as_posix()}/"
    manifest = read_manifest(manifest_path)
    kept = tuple(entry for entry in manifest.files if not entry.path.startswith(prefix))
    if len(kept) != len(manifest.files):
        write_manifest(manifest.model_copy(update={"files": kept}), manifest_path)


def check_file(file: Path, entry: ManifestFile) -> VerificationProblem | None:
    try:
        digest = hash_file(file)
    except OSError:
        return VerificationProblem(entry.path, "unreadable")
    return VerificationProblem(entry.path, "changed") if digest != entry.sha256 else None


def verify_manifest(manifest: Manifest, data_dir: Path) -> list[VerificationProblem]:
    problems: list[VerificationProblem] = []
    for entry in sorted(manifest.files, key=lambda candidate: candidate.path):
        file = data_dir / entry.path
        if not file.is_file():
            problems.append(VerificationProblem(entry.path, "missing"))
        else:
            problem = check_file(file, entry)
            if problem is not None:
                problems.append(problem)
    return problems
