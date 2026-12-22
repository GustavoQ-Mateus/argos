import zipfile
from pathlib import Path

from argos.platform.manifest.service import hash_file

FIXED_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
FILE_MODE = 0o644 << 16
PROJECT_FILES = ("vision/pyproject.toml", "vision/uv.lock")
SOURCE_FOLDER = "vision/src"
SCENARIO_FOLDER = "vision/scenarios"
MACHINE_FOLDER = "infra/machine"


def bundle_entries(repository_root: Path) -> list[tuple[str, Path]]:
    entries = [(name, repository_root / name) for name in PROJECT_FILES]
    entries += [(path.relative_to(repository_root).as_posix(), path) for path in source_files(repository_root)]
    scenarios = (repository_root / SCENARIO_FOLDER).glob("*.json")
    entries += [(path.relative_to(repository_root).as_posix(), path) for path in scenarios]
    machine = repository_root / MACHINE_FOLDER
    entries += [
        (f"machine/{path.relative_to(machine).as_posix()}", path) for path in machine.rglob("*") if path.is_file()
    ]
    return sorted(entries)


def source_files(repository_root: Path) -> list[Path]:
    return [path for path in (repository_root / SOURCE_FOLDER).rglob("*.py") if path.is_file()]


def build_bundle(repository_root: Path, destination: Path) -> str:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w") as archive:
        for name, path in bundle_entries(repository_root):
            information = zipfile.ZipInfo(name, FIXED_TIMESTAMP)
            information.compress_type = zipfile.ZIP_DEFLATED
            information.external_attr = FILE_MODE
            archive.writestr(information, path.read_bytes().replace(b"\r\n", b"\n"))
    return hash_file(destination)
