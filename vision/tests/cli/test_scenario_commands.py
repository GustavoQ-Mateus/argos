import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from argos.cli import scenario_commands
from argos.cli.main import app

runner = CliRunner()

SCENARIOS = {"eval01": ("evaluation", 2001), "showcase01": ("showcase", 3001), "val01": ("validation", 1001)}


@pytest.fixture
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    definitions = tmp_path / "definitions"
    definitions.mkdir()
    for identifier, (usage, seed) in SCENARIOS.items():
        document = {
            "id": identifier,
            "usage": usage,
            "seed": seed,
            "weather": "sunny",
            "duration_seconds": 40 if usage == "showcase" else 60,
            "frames_per_second": 30 if usage == "showcase" else 10,
        }
        (definitions / f"{identifier}.json").write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setattr(scenario_commands, "DEFINITIONS_PATH", definitions)
    monkeypatch.setenv("ARGOS_DATA_DIR", str(tmp_path / "data"))
    return tmp_path / "data"


def report(data_dir: Path, scenario: str, seed: int, passed: bool) -> None:
    folder = data_dir / "scenarios" / scenario
    folder.mkdir(parents=True)
    problems = [] if passed else ["vehicle-03 (target) is not clearly seen"]
    content = {"scenario": scenario, "seed": seed, "passed": passed, "problems": problems}
    (folder / "report.json").write_text(json.dumps(content), encoding="utf-8")


def test_pending_lists_validation_then_evaluation_then_showcase_ready_for_the_run_option(data_dir: Path) -> None:
    result = runner.invoke(app, ["scenarios", "pending"])

    assert result.exit_code == 0, result.output
    assert result.stdout == "val01,eval01,showcase01\n"


def test_pending_leaves_out_what_already_passed(data_dir: Path) -> None:
    report(data_dir, "val01", 1001, passed=True)

    assert runner.invoke(app, ["scenarios", "pending"]).stdout == "eval01,showcase01\n"


def test_a_rejected_scenario_is_not_listed_until_its_seed_changes(data_dir: Path) -> None:
    report(data_dir, "eval01", 2001, passed=False)

    result = runner.invoke(app, ["scenarios", "pending"])

    assert result.stdout == "val01,showcase01\n"
    assert "eval01 was rejected, change its seed" in result.stderr
    assert "is not clearly seen" in result.stderr


def test_a_report_of_an_older_seed_counts_as_pending(data_dir: Path) -> None:
    report(data_dir, "val01", 9999, passed=True)

    assert runner.invoke(app, ["scenarios", "pending"]).stdout.startswith("val01,")


def test_nothing_pending_prints_no_list(data_dir: Path) -> None:
    for identifier, (_, seed) in SCENARIOS.items():
        report(data_dir, identifier, seed, passed=True)

    result = runner.invoke(app, ["scenarios", "pending"])

    assert result.exit_code == 0
    assert result.stdout == ""
    assert "No scenario is waiting" in result.stderr
