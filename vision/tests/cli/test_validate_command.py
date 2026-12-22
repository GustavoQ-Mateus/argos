from pathlib import Path

import pytest
from typer.testing import CliRunner

from argos.cli import validate_command
from argos.cli.main import app
from argos.evaluation.adapters.validation_scenarios import ScenarioRefusedError

runner = CliRunner()


def test_the_command_is_listed_with_the_other_tools() -> None:
    result = runner.invoke(app, ["--help"])

    assert "validate-models" in result.output


def test_a_refused_scenario_stops_the_command_with_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(data_dir: Path, output: Path) -> Path:
        raise ScenarioRefusedError("usage_is_not_validation")

    monkeypatch.setattr(validate_command, "run", refuse)

    result = runner.invoke(app, ["validate-models"])

    assert result.exit_code == validate_command.FAILURE_EXIT_CODE


def test_a_finished_validation_exits_cleanly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    received: list[Path] = []

    def finish(data_dir: Path, output: Path) -> Path:
        received.append(output)
        return output / "limits.json"

    monkeypatch.setattr(validate_command, "run", finish)

    result = runner.invoke(app, ["validate-models", "--output", str(tmp_path)])

    assert result.exit_code == 0
    assert received == [tmp_path]
