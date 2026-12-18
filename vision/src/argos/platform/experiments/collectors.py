import re
import shutil
import subprocess
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib import metadata
from pathlib import Path
from platform import python_version

from argos.platform.config import REPOSITORY_ROOT
from argos.platform.manifest.errors import ManifestError
from argos.platform.manifest.store import DEFAULT_MANIFEST_PATH, read_manifest

GIT_COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")
REQUIREMENT_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")
PACKAGE_NAME = "argos"
NO_GPU = "none"
GPU_PROGRAM = "nvidia-smi"
GPU_QUERY = ["--query-gpu=name,driver_version", "--format=csv,noheader"]
GPU_SEPARATOR = "; "
SUBPROCESS_TIMEOUT_SECONDS = 10

Runner = Callable[..., subprocess.CompletedProcess[str]]
Finder = Callable[[str], str | None]


@dataclass(frozen=True, slots=True)
class GpuInfo:
    name: str
    driver: str


@dataclass(frozen=True, slots=True)
class Collectors:
    git_commit: Callable[[], str | None]
    git_dirty: Callable[[], bool | None]
    python_version: Callable[[], str | None]
    libraries: Callable[[], Mapping[str, str] | None]
    gpu: Callable[[], str | None]
    gpu_driver: Callable[[], str | None]
    manifest_sha256: Callable[[], str | None]


def run_git(root: Path, *arguments: str) -> str | None:
    git = shutil.which("git")
    if git is None:
        return None
    try:
        completed = subprocess.run(
            [git, "-C", str(root), *arguments],
            capture_output=True,
            text=True,
            timeout=SUBPROCESS_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return completed.stdout if completed.returncode == 0 else None


def collect_git_commit(root: Path) -> str | None:
    output = run_git(root, "rev-parse", "HEAD")
    return output.strip() if output is not None else None


def collect_git_dirty(root: Path) -> bool | None:
    output = run_git(root, "status", "--porcelain", "--untracked-files=all")
    return bool(output.strip()) if output is not None else None


def collect_libraries() -> Mapping[str, str] | None:
    try:
        requirements = metadata.requires(PACKAGE_NAME) or []
        names = [
            match.group(0) for requirement in requirements if (match := REQUIREMENT_NAME_PATTERN.match(requirement))
        ]
        return {name: metadata.version(name) for name in names}
    except metadata.PackageNotFoundError:
        return None


def read_gpu(which: Finder = shutil.which, run: Runner = subprocess.run) -> GpuInfo | None:
    program = which(GPU_PROGRAM)
    if program is None:
        return GpuInfo(NO_GPU, NO_GPU)
    try:
        completed = run(
            [program, *GPU_QUERY], capture_output=True, text=True, timeout=SUBPROCESS_TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    rows = [line.rsplit(",", 1) for line in completed.stdout.splitlines() if line.strip()]
    if not rows or any(len(row) != 2 for row in rows):
        return None
    names = [row[0].strip() for row in rows]
    drivers = sorted({row[1].strip() for row in rows})
    return GpuInfo(GPU_SEPARATOR.join(names), GPU_SEPARATOR.join(drivers))


def collect_manifest_sha256(manifest_path: Path) -> str | None:
    try:
        return read_manifest(manifest_path).content_hash()
    except ManifestError:
        return None


def default_collectors(root: Path = REPOSITORY_ROOT, manifest_path: Path = DEFAULT_MANIFEST_PATH) -> Collectors:
    gpu_info = cache(read_gpu)

    def gpu_name() -> str | None:
        info = gpu_info()
        return info.name if info else None

    def gpu_driver() -> str | None:
        info = gpu_info()
        return info.driver if info else None

    return Collectors(
        git_commit=lambda: collect_git_commit(root),
        git_dirty=lambda: collect_git_dirty(root),
        python_version=python_version,
        libraries=collect_libraries,
        gpu=gpu_name,
        gpu_driver=gpu_driver,
        manifest_sha256=lambda: collect_manifest_sha256(manifest_path),
    )
