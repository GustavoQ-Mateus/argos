import json
from pathlib import Path
from typing import Any

from tests.evaluation.generator.fake_simulator import FakeSimulator, FakeVideo

from argos.evaluation.domain.planner import plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather
from argos.evaluation.generator.generate import generate_scenario

DEFINITION = ScenarioDefinition("val01", Usage.VALIDATION, 1001, Weather.SUNNY, 60, 10)
LOADED = [vehicle for vehicle in plan_scenario(DEFINITION).vehicles if vehicle.cargo]


def generate(tmp_path: Path, simulator: FakeSimulator) -> Any:
    generate_scenario(DEFINITION, simulator, FakeVideo, tmp_path)
    return json.loads((tmp_path / "scenarios" / "val01" / "report.json").read_text(encoding="utf-8"))


def files_of(tmp_path: Path) -> list[str]:
    return sorted(path.name for path in (tmp_path / "scenarios" / "val01").iterdir())


def test_every_car_with_cargo_is_tried_before_the_recording_starts(tmp_path: Path) -> None:
    simulator = FakeSimulator()

    report = generate(tmp_path, simulator)

    [recording] = simulator.recorded
    assert recording.tried == [vehicle.identity for vehicle in LOADED]
    assert recording.tried_before_recording
    assert [entry["identity"] for entry in report["cargo_check"]] == recording.tried
    assert all(entry["moved_meters"] == 6.0 for entry in report["cargo_check"])
    assert "cargo_check" in report["seconds_by_step"]
    assert report["passed"]


def test_a_car_that_does_not_move_with_its_cargo_rejects_the_scenario_before_recording(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator(moved_with_cargo=0.4))

    assert not report["passed"]
    assert report["problems"] == [
        f"{vehicle.identity} ({vehicle.role}) did not move with its cargo" for vehicle in LOADED
    ]
    assert files_of(tmp_path) == ["report.json"]


def test_cargo_far_above_the_roof_rejects_the_scenario_before_recording(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator(floating_cargo=True))

    assert not report["passed"]
    assert all("does not rest on the roof" in problem for problem in report["problems"])
    assert len(report["problems"]) == len(LOADED)
    assert files_of(tmp_path) == ["report.json"]


def test_cargo_missing_on_a_car_seen_whole_rejects_the_scenario_before_recording(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator(sunk_cargo=True))

    assert not report["passed"]
    assert report["problems"] == [
        f"the cargo of {vehicle.identity} is not above the roof of the car seen whole" for vehicle in LOADED
    ]


def test_cargo_hidden_with_the_car_behind_scenery_is_left_for_the_recording_to_judge(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator(sunk_cargo=True, hidden_in_trial=True))

    assert "frames" in report
    assert not any("seen whole" in problem for problem in report["problems"])


def test_a_car_that_cannot_be_placed_for_the_check_is_left_for_the_recording_to_judge(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator(trials_fail=True))

    assert report["passed"]
    assert [entry["placed"] for entry in report["cargo_check"]] == [False] * len(LOADED)


def test_a_car_partly_hidden_is_not_judged_by_one_frame_of_its_cargo(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator(floating_cargo=True, occluded_in_trial=True))

    assert [entry["placement_judged"] for entry in report["cargo_check"]] == [False] * len(LOADED)
    assert "frames" in report


def test_the_report_says_that_a_car_seen_whole_had_its_cargo_judged(tmp_path: Path) -> None:
    report = generate(tmp_path, FakeSimulator())

    assert [entry["placement_judged"] for entry in report["cargo_check"]] == [True] * len(LOADED)
