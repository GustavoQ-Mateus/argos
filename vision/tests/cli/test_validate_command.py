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
    def refuse(data_dir: Path, output: Path, refit_from: Path | None = None) -> Path:
        raise ScenarioRefusedError("usage_is_not_validation")

    monkeypatch.setattr(validate_command, "run", refuse)

    result = runner.invoke(app, ["validate-models"])

    assert result.exit_code == validate_command.FAILURE_EXIT_CODE


def test_a_finished_validation_exits_cleanly(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    received: list[tuple[Path, Path | None]] = []

    def finish(data_dir: Path, output: Path, refit_from: Path | None = None) -> Path:
        received.append((output, refit_from))
        return output / "limits.json"

    monkeypatch.setattr(validate_command, "run", finish)

    result = runner.invoke(app, ["validate-models", "--output", str(tmp_path)])

    assert result.exit_code == 0
    assert received == [(tmp_path, None)]


def test_the_refit_option_is_passed_on(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    received: list[Path | None] = []

    def finish(data_dir: Path, output: Path, refit_from: Path | None = None) -> Path:
        received.append(refit_from)
        return output / "limits.json"

    monkeypatch.setattr(validate_command, "run", finish)

    result = runner.invoke(
        app, ["validate-models", "--output", str(tmp_path), "--refit-from", str(tmp_path / "s.json")]
    )

    assert result.exit_code == 0
    assert received == [tmp_path / "s.json"]


def test_the_chosen_detector_of_an_earlier_summary_is_read_back(tmp_path: Path) -> None:
    path = tmp_path / "summary.json"
    path.write_text(
        '{"chosen_detector": {"size": "small", "precision": "fp32", "average_precision": 0.9, "hota": 0.8,'
        ' "frames_per_second": 60.0, "peak_memory_gigabytes": 1.8}}',
        encoding="utf-8",
    )

    detector = validate_command.fixed_detector_of(path)

    assert (detector.size, detector.precision, detector.frames_per_second) == ("small", "fp32", 60.0)
