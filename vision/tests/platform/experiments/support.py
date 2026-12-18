from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import Any

from argos.platform.experiments.collectors import Collectors

COMMIT = "0123456789abcdef0123456789abcdef01234567"
MANIFEST_HASH = "f" * 64


def complete_collectors(**overrides: Callable[[], Any]) -> Collectors:
    collectors = Collectors(
        git_commit=lambda: COMMIT,
        git_dirty=lambda: False,
        python_version=lambda: "3.13.1",
        libraries=lambda: {"mlflow": "3.18.2", "structlog": "26.1.0"},
        gpu=lambda: "none",
        gpu_driver=lambda: "none",
        manifest_sha256=lambda: MANIFEST_HASH,
    )
    return replace(collectors, **overrides)


def empty_libraries() -> Mapping[str, str]:
    return {}
