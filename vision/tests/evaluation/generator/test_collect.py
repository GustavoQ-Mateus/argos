import json
import shutil
from pathlib import Path

import pytest

from argos.cli import scenario_registry
from argos.cli.scenario_registry import register_scenarios
from argos.platform.manifest.model import Manifest
from argos.platform.manifest.service import NewEntry, add_file, verify_manifest
from argos.platform.manifest.store import read_manifest, write_manifest


def write_attempt(
    data_dir: Path, session: str, scenario: str, seed: int, passed: bool = True, usage: str = "validation"
) -> None:
    folder = data_dir / "carla-probe" / session / "results" / "scenarios" / scenario
    (folder / "sensors").mkdir(parents=True)
    (folder / "video.webm").write_bytes(f"video of seed {seed}".encode())
    (folder / "sensors" / "frame-0150.npz").write_bytes(b"sensors")
    report = {"scenario": scenario, "seed": seed, "usage": usage, "passed": passed}
    (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")


def empty_manifest(tmp_path: Path) -> Path:
    path = tmp_path / "data-manifest.json"
    write_manifest(Manifest.empty(), path)
    return path


def test_a_fetched_scenario_is_copied_and_registered_with_scenario_seed_and_usage(tmp_path: Path) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, "session-20260101T000000Z", "val01", 1001)

    collected = register_scenarios(data, manifest, [])

    assert [(item.scenario, item.seed, item.passed) for item in collected] == [("val01", 1001, True)]
    entries = read_manifest(manifest).files
    assert sorted(entry.path for entry in entries) == [
        "scenarios/val01/report.json",
        "scenarios/val01/sensors/frame-0150.npz",
        "scenarios/val01/video.webm",
    ]
    assert {(entry.scenario, entry.seed, entry.usage) for entry in entries} == {("val01", 1001, "validation")}


def test_a_newer_attempt_replaces_the_files_and_the_manifest_entries(tmp_path: Path) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, "session-20260101T000000Z", "val01", 1001)
    register_scenarios(data, manifest, [])
    write_attempt(data, "session-20260102T000000Z", "val01", 2001)

    register_scenarios(data, manifest, [])

    assert (data / "scenarios" / "val01" / "video.webm").read_bytes() == b"video of seed 2001"
    assert {entry.seed for entry in read_manifest(manifest).files} == {2001}


def test_registering_twice_changes_nothing(tmp_path: Path) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, "session-20260101T000000Z", "val01", 1001)
    register_scenarios(data, manifest, [])
    before = manifest.read_bytes()

    assert register_scenarios(data, manifest, []) == []
    assert manifest.read_bytes() == before


def test_a_rejected_scenario_is_copied_to_be_looked_at_but_not_registered(tmp_path: Path) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, "session-20260101T000000Z", "val01", 1001, passed=False)

    register_scenarios(data, manifest, [])

    assert (data / "scenarios" / "val01" / "report.json").is_file()
    assert read_manifest(manifest).files == ()


def test_a_scenario_with_a_damaged_download_or_without_report_is_left_out(tmp_path: Path) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, "session-20260101T000000Z", "val01", 1001)
    write_attempt(data, "session-20260101T000000Z", "val02", 1002)
    (data / "carla-probe" / "session-20260101T000000Z" / "results" / "scenarios" / "val02" / "report.json").unlink()

    collected = register_scenarios(data, manifest, ["results/scenarios/val01/video.webm"])

    assert collected == []
    assert not (data / "scenarios").exists()


SESSION_NAME = "session-20260101T000000Z"
EVERY_FILE = ["scenarios/val01/report.json", "scenarios/val01/sensors/frame-0150.npz", "scenarios/val01/video.webm"]


def registered_paths(manifest: Path) -> list[str]:
    return sorted(entry.path for entry in read_manifest(manifest).files)


def interrupted_copy(source: Path, destination: Path) -> None:
    destination.mkdir(parents=True)
    shutil.copyfile(source / "report.json", destination / "report.json")
    raise KeyboardInterrupt


def test_an_interrupted_copy_leaves_nothing_behind_that_looks_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, SESSION_NAME, "val01", 1001)
    with monkeypatch.context() as patched:
        patched.setattr(shutil, "copytree", interrupted_copy)
        with pytest.raises(KeyboardInterrupt):
            register_scenarios(data, manifest, [])
    assert not (data / "scenarios" / "val01").exists()

    register_scenarios(data, manifest, [])

    assert (data / "scenarios" / "val01" / "video.webm").read_bytes() == b"video of seed 1001"
    assert registered_paths(manifest) == EVERY_FILE
    assert [folder.name for folder in data.iterdir() if folder.name.startswith("scenarios")] == ["scenarios"]


@pytest.mark.parametrize("passed", [True, False])
def test_an_incomplete_copy_already_there_is_copied_again(tmp_path: Path, passed: bool) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, SESSION_NAME, "val01", 1001, passed=passed)
    source = data / "carla-probe" / SESSION_NAME / "results" / "scenarios" / "val01"
    (data / "scenarios" / "val01").mkdir(parents=True)
    shutil.copyfile(source / "report.json", data / "scenarios" / "val01" / "report.json")

    register_scenarios(data, manifest, [])

    assert (data / "scenarios" / "val01" / "video.webm").is_file()
    assert registered_paths(manifest) == (EVERY_FILE if passed else [])


def test_a_complete_copy_that_was_not_fully_registered_is_registered_on_the_next_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, SESSION_NAME, "val01", 1001)
    add_file = scenario_registry.add_file
    calls: list[Path] = []

    def interrupted_registration(*arguments: object) -> object:
        calls.append(Path(str(arguments[2])))
        if len(calls) > 1:
            raise KeyboardInterrupt
        return add_file(*arguments)  # pyright: ignore[reportArgumentType]

    with monkeypatch.context() as patched:
        patched.setattr(scenario_registry, "add_file", interrupted_registration)
        with pytest.raises(KeyboardInterrupt):
            register_scenarios(data, manifest, [])

    register_scenarios(data, manifest, [])

    assert registered_paths(manifest) == EVERY_FILE


@pytest.mark.parametrize("passed", [True, False])
def test_a_new_attempt_interrupted_before_the_manifest_changed_fixes_the_manifest_on_the_next_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, passed: bool
) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, SESSION_NAME, "val01", 1001)
    register_scenarios(data, manifest, [])
    write_attempt(data, "session-20260102T000000Z", "val01", 2001, passed=passed)

    def interrupted(*arguments: object) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patched:
        patched.setattr(scenario_registry, "forget_folder", interrupted)
        with pytest.raises(KeyboardInterrupt):
            register_scenarios(data, manifest, [])

    register_scenarios(data, manifest, [])

    assert registered_paths(manifest) == (EVERY_FILE if passed else [])
    assert verify_manifest(read_manifest(manifest), data) == []
    assert {entry.seed for entry in read_manifest(manifest).files} == ({2001} if passed else set())


def test_a_rejected_scenario_registered_by_hand_keeps_its_entries_on_the_next_fetch(tmp_path: Path) -> None:
    manifest, data = empty_manifest(tmp_path), tmp_path / "data"
    write_attempt(data, SESSION_NAME, "val01", 1001, passed=False)
    register_scenarios(data, manifest, [])
    for name in EVERY_FILE:
        add_file(manifest, data, data / name, NewEntry("made by hand", "CC-BY"))
    before = manifest.read_bytes()

    assert register_scenarios(data, manifest, []) == []
    assert manifest.read_bytes() == before
