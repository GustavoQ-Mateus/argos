import sys
from collections.abc import Mapping
from pathlib import Path

from argos.platform.experiments.privacy import MLFLOW_ENVIRONMENT
from argos.platform.experiments.tracker import artifacts_directory, tracking_uri

LOCAL_HOST = "127.0.0.1"
MLFLOW_PREFIX = "MLFLOW_"


def ui_arguments(data_dir: Path, port: int) -> list[str]:
    return [
        sys.executable,
        "-m",
        "mlflow",
        "ui",
        "--host",
        LOCAL_HOST,
        "--port",
        str(port),
        "--backend-store-uri",
        tracking_uri(data_dir),
        "--default-artifact-root",
        artifacts_directory(data_dir).as_uri(),
        "--no-serve-artifacts",
    ]


def ui_environment(base: Mapping[str, str]) -> dict[str, str]:
    environment = {name: value for name, value in base.items() if not name.upper().startswith(MLFLOW_PREFIX)}
    environment.update(MLFLOW_ENVIRONMENT)
    return environment
