import json
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from tests.evaluation.generator.fake_simulator import (
    CAR,
    HEIGHT,
    POLE,
    WIDTH,
    FakeSimulator,
    FakeVideo,
    MachineCrashError,
)

from argos.evaluation.domain.planner import Role, plan_scenario
from argos.evaluation.domain.scenario import Weather, load_definition
from argos.evaluation.domain.views import SAMPLE_VARIANTS
from argos.evaluation.generator import run
from argos.evaluation.generator.generate import generate_scenario
from argos.evaluation.generator.pending import backlog
from argos.evaluation.generator.samples import sample_plan

VISION = Path(__file__).resolve().parents[3]
DEFINITIONS = VISION / "scenarios"
DEFINITION = load_definition(DEFINITIONS / "val01.json")


def waiting(results: Path) -> list[str]:
    found = backlog(DEFINITIONS, results / "scenarios")
    return [*found.to_generate, *found.rejected]


def folder_of(results: Path) -> Path:
    return results / "scenarios" / "val01"


def read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_a_scenario_leaves_its_video_ground_truth_sensor_samples_and_report(tmp_path: Path) -> None:
    report = generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    folder = folder_of(tmp_path)
    assert report["passed"], report["problems"]
    assert read(folder / "report.json")["frames"] == 600
    assert (folder / "video.webm").read_bytes() == b"600 frames"
    assert len(list((folder / "sensors").glob("*.npz"))) == 3
    assert not list(folder.glob("*.part"))


def test_the_ground_truth_has_every_vehicle_with_its_attributes_and_boxes_per_frame(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    truth = read(folder_of(tmp_path) / "ground-truth.json")

    assert (truth["width"], truth["height"], truth["frames_per_second"]) == (WIDTH, HEIGHT, 10)
    assert len(truth["vehicles"]) == 14
    target = next(vehicle for vehicle in truth["vehicles"] if vehicle["role"] == "target")
    assert target["cargo"] is True
    assert target["body_style"] == "suv"
    assert len(truth["frames"]) == 600
    first = truth["frames"][0]["vehicles"][0]
    assert first["box"] == {"left": 272, "top": 148, "width": 96, "height": 64}
    assert first["visible_share"] == 1.0
    assert truth["frames"][30]["vehicles"] == []
    assert "plate" not in json.dumps(truth).lower()


def test_a_crash_halfway_leaves_no_report_and_the_scenario_is_generated_again(tmp_path: Path) -> None:
    with pytest.raises(MachineCrashError):
        generate_scenario(DEFINITION, FakeSimulator(fail_at=300), FakeVideo, tmp_path)

    assert not (folder_of(tmp_path) / "report.json").exists()
    assert "val01" in waiting(tmp_path)

    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    pending = waiting(tmp_path)
    assert "val01" not in pending
    assert len(pending) == 28


def test_a_crash_while_redoing_a_scenario_removes_the_old_report(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    with pytest.raises(MachineCrashError):
        generate_scenario(DEFINITION, FakeSimulator(fail_at=10), FakeVideo, tmp_path)

    assert "val01" in waiting(tmp_path)


def test_a_process_killed_halfway_leaves_the_scenario_pending(tmp_path: Path) -> None:
    program = (
        "import os, sys\n"
        "sys.path.insert(0, '.')\n"
        "from tests.evaluation.generator.fake_simulator import FakeSimulator, FakeVideo\n"
        "from argos.evaluation.generator import run\n"
        "simulator = FakeSimulator(fail_at=300, crash=lambda: os._exit(9))\n"
        "run.main(sys.argv[1:], lambda host: simulator, lambda ffmpeg: FakeVideo)\n"
    )
    arguments = ["--run", "val01", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    completed = subprocess.run(
        [sys.executable, "-c", program, *arguments], cwd=VISION, capture_output=True, timeout=120, check=False
    )

    assert completed.returncode == 9, completed.stderr
    assert not (folder_of(tmp_path) / "report.json").exists()
    assert "val01" in waiting(tmp_path)


def test_a_rejected_scenario_says_why_and_stays_pending(tmp_path: Path) -> None:
    target = next(v for v in plan_scenario(DEFINITION).vehicles if v.role == Role.TARGET)

    report = generate_scenario(DEFINITION, FakeSimulator(hidden={target.identity}), FakeVideo, tmp_path)

    assert not report["passed"]
    problems = read(folder_of(tmp_path) / "report.json")["problems"]
    assert f"{target.identity} (target) is not clearly seen" in problems
    assert "val01" in waiting(tmp_path)


def test_the_entry_point_runs_one_scenario_and_answers_with_the_result(tmp_path: Path) -> None:
    arguments = ["--run", "val01", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(arguments, lambda host: FakeSimulator(), lambda ffmpeg: FakeVideo)

    assert code == 0
    assert read(folder_of(tmp_path) / "report.json")["passed"] is True


def test_the_samples_are_full_size_png_files_with_their_settings(tmp_path: Path) -> None:
    simulator = FakeSimulator()
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(arguments, lambda host: simulator, lambda ffmpeg: FakeVideo)

    assert code == 0
    samples = tmp_path / "samples"
    assert sorted(path.name for path in samples.glob("*.png")) == [f"sample-{name}.png" for name in "abcde"]
    header = (samples / "sample-a.png").read_bytes()[16:24]
    assert struct.unpack(">II", header) == (WIDTH, HEIGHT)
    report = read(samples / "sample-a.json")
    assert report["profile"] == "LegacyCCD"
    assert report["target_width_share"] >= 0.25
    assert [view.profile for view in simulator.views] == [
        "LegacyCCD",
        "Cinematic",
        "AutomotiveHDRClean",
        "GoPro",
        "Dashcam",
    ]


def test_a_vehicle_without_ground_truth_in_the_picture_rejects_the_scenario(tmp_path: Path) -> None:
    report = generate_scenario(DEFINITION, FakeSimulator(parked_vehicle=True), FakeVideo, tmp_path)

    saved = read(folder_of(tmp_path) / "report.json")
    assert not report["passed"]
    assert saved["frames_with_unclaimed_vehicles"] == 600
    assert saved["largest_unclaimed_vehicle_pixels"] == 2400
    assert "a vehicle without ground truth is visible in 600 frames" in saved["problems"]


def test_the_sample_without_traffic_has_only_its_target_entering_first() -> None:
    for variant in (item for item in SAMPLE_VARIANTS if not item.traffic):
        plan = sample_plan(variant)

        assert [vehicle.role for vehicle in plan.vehicles] == [Role.TARGET]
        assert plan.vehicles[0].cargo == variant.cargo
        assert plan.vehicles[0].entry_seconds < 0


def test_a_sample_that_fails_is_recorded_and_the_others_are_still_captured(tmp_path: Path) -> None:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(arguments, lambda host: FakeSimulator(broken_profile="Cinematic"), lambda ffmpeg: FakeVideo)

    samples = tmp_path / "samples"
    assert code == 1
    assert sorted(path.name for path in samples.glob("*.png")) == [f"sample-{name}.png" for name in "acde"]
    assert read(samples / "sample-b.json") == {
        "sample": "b",
        "passed": False,
        "error": "this camera profile is not there",
    }
    assert (samples / "sample-a.npz").is_file()
    assert read(samples / "sample-a.json")["wall_seconds"] >= 0


def test_vehicles_partly_hidden_by_a_vehicle_are_compared_with_the_same_vehicle_alone(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(occluder=CAR), FakeVideo, tmp_path)

    checks = read(folder_of(tmp_path) / "report.json")["alone_checks"]

    assert len(checks) == 5
    assert len({check["identity"] for check in checks}) == 5
    assert all(0.7 <= check["estimated_share_counting_only_vehicles"] <= 0.8 for check in checks)
    assert all(abs(check["difference"]) <= 0.02 for check in checks)


def test_a_vehicle_hidden_only_by_a_pole_is_not_compared_because_the_pole_stays(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(occluder=POLE), FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")
    truth = read(folder_of(tmp_path) / "ground-truth.json")

    assert report["alone_checks"] == []
    hidden = truth["frames"][0]["vehicles"][0]
    assert 0.7 <= hidden["visible_share"] <= 0.8
    assert hidden["share_counting_only_vehicles"] == 1.0


def test_the_report_says_how_long_each_step_took(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    steps = read(folder_of(tmp_path) / "report.json")["seconds_by_step"]

    assert set(steps) == {
        "setup",
        "simulator",
        "video",
        "waiting_for_ground_truth",
        "sensor_samples",
        "alone_checks",
        "hidden_vehicles",
    }


def test_a_vehicle_without_ground_truth_is_saved_with_its_box_in_every_frame(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(parked_vehicle=True), FakeVideo, tmp_path)

    truth = read(folder_of(tmp_path) / "ground-truth.json")

    assert truth["frames"][30]["unclaimed"] == [
        {"box": {"left": 20, "top": 20, "width": 80, "height": 30}, "pixels": 2400}
    ]


def test_a_sample_whose_target_is_never_annotated_still_leaves_the_picture_and_the_sensors(tmp_path: Path) -> None:
    targets = {
        vehicle.identity
        for variant in SAMPLE_VARIANTS
        for vehicle in sample_plan(variant).vehicles
        if vehicle.role == Role.TARGET
    }
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(arguments, lambda host: FakeSimulator(hidden=targets), lambda ffmpeg: FakeVideo)

    samples = tmp_path / "samples"
    assert code == 1
    report = read(samples / "sample-a.json")
    assert report["passed"] is False
    assert report["file"] == "sample-a.png"
    assert "target" not in report
    assert (samples / "sample-a.png").is_file()
    assert (samples / "sample-a.npz").is_file()


def test_the_sample_with_traffic_keeps_every_vehicle_and_loads_the_target() -> None:
    with_traffic = [variant for variant in SAMPLE_VARIANTS if variant.traffic]

    assert with_traffic
    for variant in with_traffic:
        plan = sample_plan(variant)
        target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
        assert len(plan.vehicles) == 14
        assert target.cargo == variant.cargo


def test_two_sunny_samples_have_a_low_afternoon_sun_with_different_directions() -> None:
    low = [variant for variant in SAMPLE_VARIANTS if variant.view.sun is not None]

    assert len(low) == 2
    assert all(variant.weather == Weather.SUNNY for variant in low)
    assert all(10.0 <= variant.view.sun.altitude_degrees <= 30.0 for variant in low if variant.view.sun)
    assert len({variant.view.sun.degrees_from_camera_heading for variant in low if variant.view.sun}) == 2


def test_the_sample_report_says_whether_there_is_traffic_and_where_the_low_sun_is(tmp_path: Path) -> None:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    run.main(arguments, lambda host: FakeSimulator(), lambda ffmpeg: FakeVideo)

    low = read(tmp_path / "samples" / "sample-b.json")
    assert low["traffic"] is False
    assert low["low_sun"] == {"altitude_degrees": 18.0, "degrees_from_camera_heading": 90.0}
    noon = read(tmp_path / "samples" / "sample-a.json")
    assert noon["traffic"] is True
    assert noon["low_sun"] is None


def test_the_showcase_target_and_the_target_of_every_sample_are_gray_suvs() -> None:
    showcase = plan_scenario(load_definition(DEFINITIONS / "showcase01.json"))
    plans = [showcase, *[sample_plan(variant) for variant in SAMPLE_VARIANTS]]
    targets = [vehicle for plan in plans for vehicle in plan.vehicles if vehicle.role == Role.TARGET]

    assert {target.color for target in targets} == {"gray"}
    assert targets[0].model == "vehicle.nissan.patrol"
    assert {target.model for target in targets} == {"vehicle.nissan.patrol", "vehicle.kia.niro"}


def test_the_samples_with_traffic_film_the_plan_of_the_showcase_video() -> None:
    showcase = plan_scenario(load_definition(DEFINITIONS / "showcase01.json"))

    for variant in (item for item in SAMPLE_VARIANTS if item.traffic):
        plan = sample_plan(variant)

        assert plan.vehicles == showcase.vehicles
        assert plan.spot_choice == showcase.spot_choice


def test_a_floating_cargo_rejects_the_scenario(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(floating_cargo=True), FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")
    loaded = [vehicle.identity for vehicle in plan_scenario(DEFINITION).vehicles if vehicle.cargo]
    assert report["passed"] is False
    assert [problem.split()[3] for problem in report["problems"]] == loaded
    assert all("does not rest on the roof" in problem for problem in report["problems"])


def test_the_report_says_how_well_each_cargo_sits_on_its_roof(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")
    loaded = [vehicle.identity for vehicle in plan_scenario(DEFINITION).vehicles if vehicle.cargo]
    assert [entry["identity"] for entry in report["cargo"]] == loaded
    assert {entry["share_inside_box"] for entry in report["cargo"]} == {1.0}
    assert all(entry["roof_gap_meters"] <= 0.03 for entry in report["cargo"])


def test_a_sample_with_a_floating_cargo_does_not_pass(tmp_path: Path) -> None:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    run.main(arguments, lambda host: FakeSimulator(floating_cargo=True), lambda ffmpeg: FakeVideo)

    report = read(tmp_path / "samples" / "sample-a.json")
    assert report["passed"] is False
    assert "does not rest on the roof" in report["problems"][0]
    assert (tmp_path / "samples" / "sample-a.png").is_file()


def test_the_report_lists_the_frames_measured_against_the_vehicle_alone(tmp_path: Path) -> None:
    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")

    assert report["frames_measured_alone"] == []
    assert "hidden_vehicles" in report["seconds_by_step"]
