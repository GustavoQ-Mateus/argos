import json
from pathlib import Path

from tests.platform.manifest.support import contract_errors
from typer.testing import CliRunner

from argos.cli.main import app

runner = CliRunner()


def create_data_file(project: Path, name: str = "a.bin", content: bytes = b"hello") -> Path:
    file = project / "data" / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content)
    return file


def add_arguments(file: Path) -> list[str]:
    return ["data", "add", str(file), "--origin", "generated here", "--license", "CC-BY-4.0"]


def test_add_registers_the_file_and_the_manifest_passes_the_contract(project: Path) -> None:
    file = create_data_file(project)

    result = runner.invoke(app, add_arguments(file))

    assert result.exit_code == 0, result.stderr
    manifest = json.loads((project / "data-manifest.json").read_text(encoding="utf-8"))
    assert [entry["path"] for entry in manifest["files"]] == ["a.bin"]
    assert not contract_errors(manifest)


def test_add_refuses_a_file_outside_the_data_folder_with_a_stable_code(project: Path) -> None:
    outside = project / "outside.bin"
    outside.write_bytes(b"x")

    result = runner.invoke(app, add_arguments(outside))

    assert result.exit_code == 1
    assert json.loads(result.stderr.strip().splitlines()[-1])["code"] == "file_outside_data_dir"


def test_add_without_origin_or_license_is_a_usage_error(project: Path) -> None:
    file = create_data_file(project)

    without_origin = runner.invoke(app, ["data", "add", str(file), "--license", "MIT"])
    without_license = runner.invoke(app, ["data", "add", str(file), "--origin", "here"])

    assert without_origin.exit_code == 2
    assert without_license.exit_code == 2


def test_add_with_scenario_but_no_seed_is_refused(project: Path) -> None:
    file = create_data_file(project)

    result = runner.invoke(app, [*add_arguments(file), "--scenario", "town-1"])

    assert result.exit_code == 1
    assert json.loads(result.stderr.strip().splitlines()[-1])["code"] == "invalid_entry"


def test_verify_passes_for_the_empty_manifest_without_a_data_folder(project: Path) -> None:
    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code == 0, result.stderr


def test_verify_fails_naming_the_changed_and_the_missing_file(project: Path) -> None:
    changed = create_data_file(project, "changed.bin")
    gone = create_data_file(project, "gone.bin", b"other")
    runner.invoke(app, add_arguments(changed))
    runner.invoke(app, add_arguments(gone))
    changed.write_bytes(b"different")
    gone.unlink()

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code == 1
    problems = {
        (entry["path"], entry["problem"])
        for line in result.stderr.splitlines()
        if (entry := json.loads(line))["event"] == "manifest_problem"
    }
    assert problems == {("changed.bin", "changed"), ("gone.bin", "missing")}


def test_verify_passes_after_adding(project: Path) -> None:
    runner.invoke(app, add_arguments(create_data_file(project)))

    result = runner.invoke(app, ["data", "verify"])

    assert result.exit_code == 0, result.stderr
