import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from mlflow import MlflowClient
from tests.platform.experiments.support import complete_collectors
from typer.testing import CliRunner

from argos.cli import experiment_commands
from argos.cli.main import app
from argos.platform.experiments.collectors import Collectors
from argos.platform.experiments.tracker import tracking_uri

runner = CliRunner()


def lines(stderr: str) -> list[dict[str, Any]]:
    return [json.loads(line) for line in stderr.splitlines() if line.strip()]


def use_collectors(monkeypatch: pytest.MonkeyPatch, collectors: Collectors) -> None:
    monkeypatch.setattr(experiment_commands, "build_collectors", lambda: collectors)


@pytest.mark.integration
def test_smoke_records_the_run_and_logs_its_id(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    use_collectors(monkeypatch, complete_collectors())

    result = runner.invoke(app, ["experiment", "smoke", "--seed", "7"])

    assert result.exit_code == 0, result.stderr
    entries = lines(result.stderr)
    recorded = next(entry for entry in entries if entry["event"] == "experiment_recorded")
    assert recorded["run_id"] == recorded["recorded_run_id"]
    assert (project / "data" / "mlflow" / "mlflow.db").is_file()


def test_smoke_without_a_seed_is_a_usage_error_and_creates_nothing(project: Path) -> None:
    result = runner.invoke(app, ["experiment", "smoke"])

    assert result.exit_code == 2
    assert not (project / "data").exists()


def test_smoke_is_refused_when_a_required_field_is_missing_and_nothing_is_written(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_collectors(monkeypatch, complete_collectors(git_commit=lambda: None))

    result = runner.invoke(app, ["experiment", "smoke", "--seed", "7"])

    assert result.exit_code == 1
    refusal = next(entry for entry in lines(result.stderr) if entry["event"] == "experiment_refused")
    assert refusal["fields"] == ["git_commit"]
    assert not (project / "data").exists()


@pytest.mark.integration
def test_smoke_with_a_deleted_experiment_is_refused_with_a_clear_event(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    use_collectors(monkeypatch, complete_collectors())
    assert runner.invoke(app, ["experiment", "smoke", "--seed", "7"]).exit_code == 0
    uri = tracking_uri(project / "data")
    client = MlflowClient(tracking_uri=uri, registry_uri=uri)
    experiment = client.get_experiment_by_name("argos")
    assert experiment is not None
    client.delete_experiment(experiment.experiment_id)

    result = runner.invoke(app, ["experiment", "smoke", "--seed", "8"])

    assert result.exit_code == 1
    refusal = next(entry for entry in lines(result.stderr) if entry["event"] == "experiment_deleted")
    assert "restore" in refusal["detail"]
    assert "Traceback" not in result.stderr + result.stdout


def test_ui_starts_mlflow_only_on_the_local_address_without_usage_tracking(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    captured: dict[str, Any] = {}

    def fake_run(arguments: list[str], env: dict[str, str], check: bool) -> subprocess.CompletedProcess[str]:
        captured.update(arguments=arguments, env=env)
        return subprocess.CompletedProcess(arguments, 0)

    monkeypatch.setattr(experiment_commands.subprocess, "run", fake_run)
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://elsewhere")

    result = runner.invoke(app, ["experiment", "ui", "--port", "5123"])

    assert result.exit_code == 0, result.stderr
    arguments = captured["arguments"]
    assert arguments[arguments.index("--host") + 1] == "127.0.0.1"
    assert arguments[arguments.index("--port") + 1] == "5123"
    assert captured["env"]["MLFLOW_DISABLE_TELEMETRY"] == "true"
    assert captured["env"]["DO_NOT_TRACK"] == "true"
    assert "MLFLOW_TRACKING_URI" not in captured["env"]


SMOKE_PROCESS = (
    "import sys; from pathlib import Path; import argos.cli.main as main;"
    "main.PROJECT_ROOT = Path(sys.argv.pop(1)); main.app()"
)
STRIPPED_PREFIXES = ("ARGOS_", "MLFLOW_", "DO_NOT_TRACK")
STRIPPED_NAMES = {"CI", "PYTEST_CURRENT_TEST", "GITHUB_ACTIONS"}


@pytest.mark.integration
def test_real_smoke_process_writes_only_json_lines_and_leaves_no_stray_folders(tmp_path: Path) -> None:
    working = tmp_path / "working"
    working.mkdir()
    environment = {
        name: value
        for name, value in os.environ.items()
        if not name.startswith(STRIPPED_PREFIXES) and name not in STRIPPED_NAMES
    }
    environment["ARGOS_DATA_DIR"] = str(tmp_path / "data")

    result = subprocess.run(
        [sys.executable, "-c", SMOKE_PROCESS, str(tmp_path / "root"), "experiment", "smoke", "--seed", "7"],
        cwd=working,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    entries = lines(result.stderr)
    assert entries
    for entry in entries:
        assert {"level", "timestamp", "event"} <= entry.keys()
        assert entry["timestamp"].endswith("Z")
    assert str(Path.home()) not in result.stderr
    assert list(working.iterdir()) == []
    assert (tmp_path / "data" / "mlflow" / "mlflow.db").is_file()
