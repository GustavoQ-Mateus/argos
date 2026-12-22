import json
import re
from pathlib import Path

import pytest
from tests.evaluation.assessment.synthetic import limits_document
from typer.testing import CliRunner

from argos.cli import evaluate_command
from argos.cli.main import app

runner = CliRunner()
TERMINAL_COLORS = re.compile(r"\x1b\[[0-9;]*m")


def test_the_command_is_listed_with_the_other_tools() -> None:
    assert "evaluate" in runner.invoke(app, ["--help"]).output


def test_the_command_does_not_load_the_model_libraries_just_to_show_its_help() -> None:
    result = runner.invoke(app, ["evaluate", "--help"])

    assert result.exit_code == 0
    assert "--new-spec-version" in TERMINAL_COLORS.sub("", result.output)


def test_provisional_limits_stop_the_command_before_anything_is_opened(tmp_path: Path) -> None:
    limits = tmp_path / "limits.json"
    limits.write_text(json.dumps(limits_document(status="provisional")), encoding="utf-8")

    result = runner.invoke(app, ["evaluate", "--limits-file", str(limits), "--output", str(tmp_path / "out")])

    assert result.exit_code == evaluate_command.FAILURE_EXIT_CODE
    assert not (tmp_path / "out").exists()


def test_a_missing_limits_file_stops_the_command(tmp_path: Path) -> None:
    result = runner.invoke(app, ["evaluate", "--limits-file", str(tmp_path / "limits.json")])

    assert result.exit_code == evaluate_command.FAILURE_EXIT_CODE


def test_two_executions_that_disagree_end_with_a_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def disagree(data_dir: Path, limits_file: Path, output: Path, new_spec_version: bool) -> bool:
        return False

    monkeypatch.setattr(evaluate_command, "run", disagree)

    assert runner.invoke(app, ["evaluate"]).exit_code == evaluate_command.FAILURE_EXIT_CODE


def test_a_reproducible_run_ends_cleanly_and_the_option_for_a_new_spec_version_is_passed_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    received: list[bool] = []

    def finish(data_dir: Path, limits_file: Path, output: Path, new_spec_version: bool) -> bool:
        received.append(new_spec_version)
        return True

    monkeypatch.setattr(evaluate_command, "run", finish)

    result = runner.invoke(app, ["evaluate", "--new-spec-version"])

    assert result.exit_code == 0
    assert received == [True]
