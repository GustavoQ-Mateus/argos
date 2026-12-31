import subprocess
from pathlib import Path
from typing import Any

import pytest

from argos.platform.experiments.collectors import (
    GpuInfo,
    collect_git_commit,
    collect_git_dirty,
    collect_libraries,
    read_gpu,
)

GIT_IDENTITY = ["-c", "user.name=Tester", "-c", "user.email=tester@example.org", "-c", "commit.gpgsign=false"]


def git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *GIT_IDENTITY, "-C", str(root), *arguments], capture_output=True, text=True, check=True
    )
    return completed.stdout.strip()


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    (root / "tracked.txt").write_text("one", encoding="utf-8")
    git(root, "add", "tracked.txt")
    git(root, "commit", "-q", "-m", "first")
    return root


def test_commit_is_the_head_of_the_repository(repository: Path) -> None:
    assert collect_git_commit(repository) == git(repository, "rev-parse", "HEAD")


def test_clean_repository_is_not_dirty(repository: Path) -> None:
    assert collect_git_dirty(repository) is False


def test_modified_tracked_file_makes_the_repository_dirty(repository: Path) -> None:
    (repository / "tracked.txt").write_text("two", encoding="utf-8")

    assert collect_git_dirty(repository) is True


def test_untracked_file_makes_the_repository_dirty(repository: Path) -> None:
    (repository / "new.txt").write_text("x", encoding="utf-8")

    assert collect_git_dirty(repository) is True


def test_folder_that_is_not_a_repository_gives_no_commit_and_no_dirty_flag(tmp_path: Path) -> None:
    assert collect_git_commit(tmp_path) is None
    assert collect_git_dirty(tmp_path) is None


def test_repository_without_commits_gives_no_commit(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")

    assert collect_git_commit(tmp_path) is None


def test_libraries_are_the_direct_runtime_dependencies_with_installed_versions() -> None:
    libraries = collect_libraries()

    assert libraries is not None
    assert set(libraries) == {
        "grpcio",
        "mlflow",
        "numpy",
        "protobuf",
        "pydantic",
        "pydantic-settings",
        "structlog",
        "typer",
    }
    assert all(version for version in libraries.values())


def fake_runner(output: str = "", code: int = 0, error: Exception | None = None) -> Any:
    def run(*_arguments: object, **_options: object) -> subprocess.CompletedProcess[str]:
        if error is not None:
            raise error
        return subprocess.CompletedProcess(args=[], returncode=code, stdout=output, stderr="")

    return run


def test_gpu_is_none_when_the_program_is_not_installed() -> None:
    assert read_gpu(which=lambda _name: None, run=fake_runner()) == GpuInfo("none", "none")


def test_gpu_name_and_driver_come_from_the_program() -> None:
    runner = fake_runner("NVIDIA Test Card, 551.23\n")

    assert read_gpu(which=lambda _name: "nvidia-smi", run=runner) == GpuInfo("NVIDIA Test Card", "551.23")


def test_several_gpus_are_joined_and_the_driver_is_shared() -> None:
    runner = fake_runner("Card A, 551.23\nCard B, 551.23\n")

    assert read_gpu(which=lambda _name: "nvidia-smi", run=runner) == GpuInfo("Card A; Card B", "551.23")


@pytest.mark.parametrize(
    "runner",
    [
        fake_runner("", code=9),
        fake_runner("", code=0),
        fake_runner(error=subprocess.TimeoutExpired("nvidia-smi", 10)),
        fake_runner(error=OSError("cannot run")),
        fake_runner("garbage without comma"),
    ],
)
def test_installed_program_that_fails_gives_no_answer(runner: Any) -> None:
    assert read_gpu(which=lambda _name: "nvidia-smi", run=runner) is None
