from pathlib import Path
from typing import Any

import pytest
from tools.check_licenses import DEFAULT_EXCEPTIONS, find_outside_group, load_exceptions, read_lock

LOCK_FILE = Path(__file__).resolve().parents[2] / "uv.lock"
NVIDIA_PREFIX = "nvidia-"
CUDA_TOOLKIT = "cuda-toolkit"


def entry(name: str, dependencies: tuple[str, ...] = ()) -> dict[str, Any]:
    return {"name": name, "dependencies": [{"name": dependency} for dependency in dependencies]}


def lock_with(runtime: tuple[str, ...], gpu: tuple[str, ...], others: tuple[str, ...] = ()) -> dict[str, Any]:
    root = {
        "name": "argos",
        "dependencies": [{"name": name} for name in runtime],
        "dev-dependencies": {
            "gpu": [{"name": name} for name in gpu],
            "dev": [{"name": name} for name in others],
        },
    }
    return {
        "package": [
            root,
            entry("torch", ("nvidia-example",)),
            entry("nvidia-example"),
            entry("app", ("nvidia-example",)),
            entry("tool"),
        ]
    }


def test_a_package_reached_only_through_the_gpu_group_is_inside_it() -> None:
    lock = lock_with(runtime=("tool",), gpu=("torch",))

    assert find_outside_group(lock, "gpu", ["nvidia-example"]) == []


def test_a_package_that_the_runtime_also_reaches_is_reported() -> None:
    lock = lock_with(runtime=("app",), gpu=("torch",))

    assert find_outside_group(lock, "gpu", ["nvidia-example"]) == [
        "nvidia-example is also reachable outside the gpu group"
    ]


def test_a_package_that_another_group_reaches_is_reported() -> None:
    lock = lock_with(runtime=("tool",), gpu=("torch",), others=("app",))

    assert find_outside_group(lock, "gpu", ["nvidia-example"]) == [
        "nvidia-example is also reachable outside the gpu group"
    ]


def test_a_package_the_group_does_not_reach_is_reported() -> None:
    lock = lock_with(runtime=("tool",), gpu=("tool",))

    assert find_outside_group(lock, "gpu", ["nvidia-example"]) == ["nvidia-example is not reachable from the gpu group"]


def test_a_group_the_lock_does_not_have_is_reported() -> None:
    lock = lock_with(runtime=("tool",), gpu=("torch",))

    assert find_outside_group(lock, "missing", ["nvidia-example"]) == ["the lock has no group missing"]


def test_names_are_compared_without_regard_to_dashes_and_case() -> None:
    lock = lock_with(runtime=("tool",), gpu=("torch",))

    assert find_outside_group(lock, "gpu", ["NVIDIA_Example"]) == []


def test_every_exception_with_a_group_stays_inside_that_group_in_the_real_lock() -> None:
    lock = read_lock(LOCK_FILE)
    exceptions = [exception for exception in load_exceptions(DEFAULT_EXCEPTIONS) if exception.group is not None]

    assert exceptions
    for group in {exception.group for exception in exceptions}:
        names = [exception.package for exception in exceptions if exception.group == group]
        assert group is not None
        assert find_outside_group(lock, group, names) == []


def test_every_nvidia_package_in_the_real_lock_stays_inside_the_gpu_group() -> None:
    lock = read_lock(LOCK_FILE)
    names = [
        entry["name"]
        for entry in lock["package"]
        if entry["name"].startswith(NVIDIA_PREFIX) or entry["name"] == CUDA_TOOLKIT
    ]

    assert names
    assert find_outside_group(lock, "gpu", names) == []


@pytest.mark.parametrize("group", ["gpu"])
def test_the_gpu_group_exceptions_cover_the_packages_the_adr_names(group: str) -> None:
    names = {exception.package for exception in load_exceptions(DEFAULT_EXCEPTIONS) if exception.group == group}

    assert {"nvidia-cublas", "nvidia-cudnn-cu13", "nvidia-cusparselt-cu13", "cuda-toolkit"} <= names
    assert len(names) == 13
