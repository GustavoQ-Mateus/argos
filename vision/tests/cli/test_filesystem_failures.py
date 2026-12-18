import json
import stat
from pathlib import Path

import pytest
from typer.testing import CliRunner

from argos.cli import manifest_commands
from argos.cli.main import app

runner = CliRunner()


def last_entry(stderr: str) -> dict[str, object]:
    return json.loads(stderr.strip().splitlines()[-1])


def test_data_add_into_a_read_only_manifest_fails_with_a_code_and_no_absolute_path(project: Path) -> None:
    file = project / "data" / "a.bin"
    file.parent.mkdir()
    file.write_bytes(b"x")
    manifest = project / "data-manifest.json"
    manifest.chmod(stat.S_IREAD)

    try:
        result = runner.invoke(app, ["data", "add", str(file), "--origin", "here", "--license", "MIT"])
    finally:
        manifest.chmod(stat.S_IREAD | stat.S_IWRITE)

    assert result.exit_code == 1
    assert last_entry(result.stderr)["code"] == "manifest_not_writable"
    assert str(project) not in result.stderr
    assert "Traceback" not in result.stderr + result.stdout


def test_data_verify_fails_on_an_unreadable_file_without_a_traceback(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = project / "data" / "a.bin"
    file.parent.mkdir()
    file.write_bytes(b"x")
    runner.invoke(app, ["data", "add", str(file), "--origin", "here", "--license", "MIT"])

    def refuse_to_read(_path: Path) -> str:
        raise PermissionError("locked")

    monkeypatch.setattr("argos.platform.manifest.service.hash_file", refuse_to_read)

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code == 1
    problem = next(
        entry for entry in map(json.loads, result.stderr.splitlines()) if entry["event"] == "manifest_problem"
    )
    assert problem["problem"] == "unreadable"
    assert "Traceback" not in result.stderr + result.stdout


def test_data_verify_with_an_unreadable_manifest_fails_with_a_code(project: Path) -> None:
    (project / "data-manifest.json").unlink()
    (project / "data-manifest.json").mkdir()

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code == 1
    assert last_entry(result.stderr)["code"] == "manifest_invalid"
    assert str(project) not in result.stderr


def test_experiment_ui_with_a_data_folder_that_cannot_be_prepared_fails_with_a_code(project: Path) -> None:
    (project / "data").mkdir()
    (project / "data" / "mlflow").write_text("in the way", encoding="utf-8")

    result = runner.invoke(app, ["experiment", "ui"])

    assert result.exit_code == 1
    assert last_entry(result.stderr)["event"] == "data_dir_not_writable"
    assert str(project) not in result.stderr
    assert "Traceback" not in result.stderr + result.stdout


def test_env_file_that_is_not_utf8_stops_the_command_with_a_json_line(project: Path) -> None:
    (project / ".env").write_bytes(b"ARGOS_LOG_LEVEL=\xff\xfe\x80\n")

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code == 2
    entry = last_entry(result.stderr)
    assert entry["event"] == "configuration_invalid"
    assert entry["variables"] == [".env"]
    assert str(project) not in result.stderr
    assert manifest_commands.MANIFEST_PATH.name == "data-manifest.json"
