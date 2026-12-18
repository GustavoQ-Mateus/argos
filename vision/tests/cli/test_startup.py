import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from argos.cli.main import app

runner = CliRunner()


def test_invalid_value_stops_the_command_and_names_the_variable_without_its_value(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARGOS_LOG_LEVEL", "secret-loud")

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code != 0
    assert "ARGOS_LOG_LEVEL" in result.stderr
    assert "secret-loud" not in result.stderr + result.stdout


def test_unknown_argos_variable_stops_the_command_and_names_it(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_NOT_A_SETTING", "1")

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code != 0
    assert "ARGOS_NOT_A_SETTING" in result.stderr


def test_configuration_failure_is_a_json_log_line(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_LOG_LEVEL", "LOUD")

    result = runner.invoke(app, ["data", "verify"])

    entry = json.loads(result.stderr.strip().splitlines()[-1])
    assert entry["event"] == "configuration_invalid"
    assert entry["variables"] == ["ARGOS_LOG_LEVEL"]


def test_env_file_of_the_project_root_is_used(project: Path) -> None:
    (project / ".env").write_text("ARGOS_LOG_LEVEL=LOUD\n", encoding="utf-8")

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code != 0
    assert "ARGOS_LOG_LEVEL" in result.stderr


def test_help_works_without_loading_configuration(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ARGOS_LOG_LEVEL", "LOUD")

    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
