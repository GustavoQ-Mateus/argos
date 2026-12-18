import os
import subprocess
import sys
from pathlib import Path

import pytest

from argos.platform.experiments.privacy import IN_PROCESS_ENVIRONMENT, MLFLOW_ENVIRONMENT

pytestmark = pytest.mark.integration

STRIPPED_PREFIXES = ("ARGOS_", "MLFLOW_", "DO_NOT_TRACK")
STRIPPED_NAMES = {"CI", "PYTEST_CURRENT_TEST", "GITHUB_ACTIONS"}
CHECK = (
    "import argos.platform.experiments.tracker, os;"
    "from mlflow.telemetry.utils import is_telemetry_disabled;"
    "print(is_telemetry_disabled(), os.environ.get('MLFLOW_DISABLE_TELEMETRY'), os.environ.get('DO_NOT_TRACK'))"
)


def clean_environment() -> dict[str, str]:
    return {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(STRIPPED_PREFIXES) and name not in STRIPPED_NAMES
    }


def test_usage_tracking_is_off_even_outside_of_ci_and_tests(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-c", CHECK], cwd=tmp_path, env=clean_environment(), capture_output=True, text=True, check=True
    )

    assert result.stdout.split() == ["True", "true", "true"]


def test_without_the_package_setting_the_mlflow_check_would_not_be_disabled(tmp_path: Path) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from mlflow.telemetry.utils import is_telemetry_disabled; print(is_telemetry_disabled())",
        ],
        cwd=tmp_path,
        env=clean_environment(),
        capture_output=True,
        text=True,
        check=True,
    )

    assert result.stdout.strip() == "False"


def test_environment_for_the_mlflow_process_disables_tracking_and_the_hint() -> None:
    assert MLFLOW_ENVIRONMENT["MLFLOW_DISABLE_TELEMETRY"] == "true"
    assert MLFLOW_ENVIRONMENT["DO_NOT_TRACK"] == "true"
    assert MLFLOW_ENVIRONMENT["MLFLOW_DISABLE_AGENT_HINT"] == "1"


def test_environment_of_the_command_line_process_keeps_mlflow_from_installing_its_own_log_handler() -> None:
    assert IN_PROCESS_ENVIRONMENT["MLFLOW_CONFIGURE_LOGGING"] == "false"
    assert "MLFLOW_CONFIGURE_LOGGING" not in MLFLOW_ENVIRONMENT
