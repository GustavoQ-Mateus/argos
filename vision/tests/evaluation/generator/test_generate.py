import json
import struct
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from tests.evaluation.generator.fake_simulator import (
    CAMERA,
    CAR,
    FAKE_STOPS,
    HEIGHT,
    POLE,
    WIDTH,
    FakeSimulator,
    FakeVideo,
    MachineCrashError,
)

from argos.evaluation.domain.junction import camera_poses, clear_the_lane
from argos.evaluation.domain.planner import CARGO_PROPS, Role, plan_scenario
from argos.evaluation.domain.scenario import load_definition
from argos.evaluation.domain.traffic import TrafficFailures
from argos.evaluation.domain.views import SAMPLE_VARIANTS, Sun, view_for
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
    assert report["profile"] == "GoPro"
    assert report["target_width_share"] >= 0.25
    assert [view.profile for view in simulator.views] == ["GoPro"] * 5
    assert [len(recording.filmed) for recording in simulator.recorded] == [1, 1, 1, 0, 0]
    assert len({recording.filmed[0].junction_id for recording in simulator.recorded[:3]}) == 3


def test_a_vehicle_without_ground_truth_in_the_picture_rejects_the_scenario(tmp_path: Path) -> None:
    report = generate_scenario(DEFINITION, FakeSimulator(parked_vehicle=True), FakeVideo, tmp_path)

    saved = read(folder_of(tmp_path) / "report.json")
    assert not report["passed"]
    assert saved["frames_with_unclaimed_vehicles"] == 600
    assert saved["largest_unclaimed_vehicle_pixels"] == 2400
    assert "a vehicle without ground truth is visible in 600 frames" in saved["problems"]


def test_a_sample_that_fails_is_recorded_and_the_others_are_still_captured(tmp_path: Path) -> None:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(
        arguments, lambda host: FakeSimulator(broken_view=SAMPLE_VARIANTS[1].view), lambda ffmpeg: FakeVideo
    )

    samples = tmp_path / "samples"
    assert code == 1
    assert sorted(path.name for path in samples.glob("*.png")) == [f"sample-{name}.png" for name in "acde"]
    assert read(samples / "sample-b.json") == {
        "sample": "b",
        "passed": False,
        "error": "this camera could not be set up",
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
        "cargo_check",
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
    assert code == 2
    report = read(samples / "sample-a.json")
    assert report["passed"] is False
    assert report["file"] == "sample-a.png"
    assert "target" not in report
    assert (samples / "sample-a.png").is_file()
    assert (samples / "sample-a.npz").is_file()


def test_every_sample_keeps_every_vehicle_and_loads_the_target_with_its_cargo() -> None:
    for variant in SAMPLE_VARIANTS:
        plan = sample_plan(variant)

        target = next(vehicle for vehicle in plan.vehicles if vehicle.role == Role.TARGET)
        assert len(plan.vehicles) == 14
        assert target.cargo == variant.cargo


def test_the_samples_and_the_showcase_video_share_the_standard_style() -> None:
    showcase = view_for(load_definition(DEFINITIONS / "showcase01.json"))
    views = [showcase, *[variant.view for variant in SAMPLE_VARIANTS]]

    assert {(view.profile, view.sun) for view in views} == {("GoPro", Sun(25.0, 225.0))}


def test_three_samples_stop_at_different_lights_and_two_stay_on_the_street_of_the_second_choice() -> None:
    at_lights = [variant for variant in SAMPLE_VARIANTS if variant.view.junction is not None]
    on_the_street = [variant for variant in SAMPLE_VARIANTS if variant.view.junction is None]
    spots = {(sample_plan(variant).spot_choice + variant.view.spot_offset) % 7 for variant in on_the_street}

    assert [variant.view.junction for variant in at_lights] == [0, 1, 2]
    assert len(on_the_street) == 2
    assert spots == {1}
    assert {variant.cargo for variant in SAMPLE_VARIANTS} == set(CARGO_PROPS)


def test_the_video_stops_at_a_light_and_the_measured_scenarios_never_do() -> None:
    showcase = view_for(load_definition(DEFINITIONS / "showcase01.json"))

    assert showcase.junction == 0
    assert view_for(DEFINITION).junction is None


def test_a_sample_without_a_fitting_junction_is_refused_with_the_reason_and_the_others_go_on(tmp_path: Path) -> None:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(arguments, lambda host: FakeSimulator(stops=()), lambda ffmpeg: FakeVideo)

    report = read(tmp_path / "samples" / "sample-a.json")
    assert code == 2
    assert report["problems"] == ["no junction shows the target stopped at the light with both unobstructed"]
    assert "file" not in report
    assert (tmp_path / "samples" / "sample-d.png").is_file()


def test_the_showcase_video_without_a_fitting_junction_is_refused_before_recording(tmp_path: Path) -> None:
    definition = load_definition(DEFINITIONS / "showcase01.json")

    report = generate_scenario(definition, FakeSimulator(stops=()), FakeVideo, tmp_path)

    assert report["problems"] == ["no junction shows the target stopped at the light with both unobstructed"]
    folder = tmp_path / "scenarios" / "showcase01"
    assert sorted(path.name for path in folder.iterdir()) == ["report.json"]


def test_a_junction_where_the_target_is_hidden_is_passed_over_for_the_next_one(tmp_path: Path) -> None:
    poses_of_the_first_junction = len(camera_poses(FAKE_STOPS[0], CAMERA))
    simulator = FakeSimulator(blocked_stages=poses_of_the_first_junction)

    generate_scenario(load_definition(DEFINITIONS / "showcase01.json"), simulator, FakeVideo, tmp_path)

    [recording] = simulator.recorded
    assert poses_of_the_first_junction > 0
    assert recording.staged == [FAKE_STOPS[0]] * poses_of_the_first_junction + [FAKE_STOPS[3]]
    assert recording.filmed == [FAKE_STOPS[3]]


def test_the_sample_report_says_where_the_low_sun_is(tmp_path: Path) -> None:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    run.main(arguments, lambda host: FakeSimulator(), lambda ffmpeg: FakeVideo)

    report = read(tmp_path / "samples" / "sample-b.json")
    assert report["low_sun"] == {"altitude_degrees": 25.0, "degrees_from_camera_heading": 225.0}


def test_the_showcase_target_and_the_target_of_every_sample_are_gray_suvs() -> None:
    showcase = plan_scenario(load_definition(DEFINITIONS / "showcase01.json"))
    plans = [showcase, *[sample_plan(variant) for variant in SAMPLE_VARIANTS]]
    targets = [vehicle for plan in plans for vehicle in plan.vehicles if vehicle.role == Role.TARGET]

    assert {target.color for target in targets} == {"gray"}
    assert targets[0].model == "vehicle.nissan.patrol"
    assert {target.model for target in targets} == {"vehicle.nissan.patrol"}


def test_the_samples_film_the_plan_of_the_showcase_video() -> None:
    showcase = plan_scenario(load_definition(DEFINITIONS / "showcase01.json"))

    for variant in SAMPLE_VARIANTS:
        plan = sample_plan(variant)

        filmed = showcase if variant.view.junction is None else clear_the_lane(showcase)
        assert plan.vehicles == tuple(
            replace(vehicle, cargo=variant.cargo) if vehicle.role == Role.TARGET else vehicle
            for vehicle in filmed.vehicles
        )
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


def test_the_entry_point_tells_a_rejected_scenario_apart_from_a_crash(tmp_path: Path) -> None:
    arguments = ["--run", "val01", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]

    code = run.main(arguments, lambda host: FakeSimulator(floating_cargo=True), lambda ffmpeg: FakeVideo)

    assert code == 2


def test_a_scenario_with_a_stopped_vehicle_is_rejected_and_says_which(tmp_path: Path) -> None:
    arguments = ["--run", "val01", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]
    stuck = FakeSimulator(traffic=TrafficFailures(stopped=("vehicle-01",)))

    code = run.main(arguments, lambda host: stuck, lambda ffmpeg: FakeVideo)

    report = json.loads((tmp_path / "scenarios" / "val01" / "report.json").read_text(encoding="utf-8"))
    assert code == 2
    assert report["problems"] == ["vehicle-01 (suv_other_color_with_cargo) stood still for 5 seconds or more"]


def test_too_many_hidden_vehicle_measurements_reject_the_scenario_without_measuring_any(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def too_many(frames: object, solids: object) -> int:
        return 101

    monkeypatch.setattr("argos.evaluation.generator.generate.measurements_needed", too_many)

    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")
    assert report["passed"] is False
    assert report["problems"] == ["101 vehicle positions would have to be measured alone, more than the limit of 100"]
    assert (report["frames_measured_alone"], report["visible_shares_were_measured"]) == ([], False)


def test_the_showcase_video_is_not_limited_by_the_hidden_vehicle_measurements_and_measures_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def too_many(frames: object, solids: object) -> int:
        return 323

    monkeypatch.setattr("argos.evaluation.generator.generate.measurements_needed", too_many)

    generate_scenario(load_definition(DEFINITIONS / "showcase01.json"), FakeSimulator(), FakeVideo, tmp_path)

    report = read(tmp_path / "scenarios" / "showcase01" / "report.json")
    assert report["passed"] is True
    assert report["problems"] == []
    assert (report["frames_measured_alone"], report["visible_shares_were_measured"]) == ([], False)
    assert "hidden_vehicles" not in report["seconds_by_step"]
    assert "no metric" in report["visible_shares_not_measured_reason"]


def test_the_showcase_video_still_answers_to_every_other_check(tmp_path: Path) -> None:
    simulator = FakeSimulator(traffic=TrafficFailures(stopped=("vehicle-01",)))

    generate_scenario(load_definition(DEFINITIONS / "showcase01.json"), simulator, FakeVideo, tmp_path)

    report = read(tmp_path / "scenarios" / "showcase01" / "report.json")
    assert report["passed"] is False
    assert report["visible_shares_were_measured"] is False


def test_a_measured_scenario_still_measures_the_hidden_vehicles_and_gives_no_reason_for_skipping(
    tmp_path: Path,
) -> None:
    generate_scenario(DEFINITION, FakeSimulator(), FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")
    assert report["visible_shares_were_measured"] is True
    assert "visible_shares_not_measured_reason" not in report


def test_a_scenario_already_rejected_does_not_spend_time_measuring_hidden_vehicles(tmp_path: Path) -> None:
    stuck = FakeSimulator(traffic=TrafficFailures(stopped=("vehicle-01",)))

    generate_scenario(DEFINITION, stuck, FakeVideo, tmp_path)

    report = read(folder_of(tmp_path) / "report.json")
    assert "hidden_vehicles" not in report["seconds_by_step"]
    assert report["visible_shares_were_measured"] is False


def test_a_junction_where_the_target_cannot_be_placed_is_passed_over_for_the_next_one(tmp_path: Path) -> None:
    poses_of_the_first_junction = len(camera_poses(FAKE_STOPS[0], CAMERA))
    simulator = FakeSimulator(unplaceable_stages=poses_of_the_first_junction)

    generate_scenario(load_definition(DEFINITIONS / "showcase01.json"), simulator, FakeVideo, tmp_path)

    [recording] = simulator.recorded
    assert recording.filmed == [FAKE_STOPS[3]]


def test_the_report_of_the_showcase_video_says_what_was_tried_at_each_junction(tmp_path: Path) -> None:
    poses_of_the_first_junction = len(camera_poses(FAKE_STOPS[0], CAMERA))
    simulator = FakeSimulator(blocked_stages=poses_of_the_first_junction)

    generate_scenario(load_definition(DEFINITIONS / "showcase01.json"), simulator, FakeVideo, tmp_path)

    report = read(tmp_path / "scenarios" / "showcase01" / "report.json")
    scouting = report["junction_scouting"]
    assert [entry["junction_id"] for entry in scouting] == [1] * poses_of_the_first_junction + [4]
    assert scouting[0]["visible_share"] == 0.0
    assert scouting[0]["light_pixels"] > 0
    assert "light_tag_box" in scouting[0]
    assert "projected_light_box" in scouting[0]
    assert "light_tag_box" not in scouting[-1]
    assert "junction" in report["seconds_by_step"]


def capture_with(tmp_path: Path, simulator: FakeSimulator) -> int:
    arguments = ["--run", "samples", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(tmp_path)]
    return run.main(arguments, lambda host: simulator, lambda ffmpeg: FakeVideo)


def test_every_junction_tried_by_a_sample_leaves_its_photo(tmp_path: Path) -> None:
    code = capture_with(tmp_path, FakeSimulator(blocked_stages=1000))

    samples = tmp_path / "samples"
    scouting = read(samples / "sample-a.json")["junction_scouting"]
    assert code == 2
    assert [entry["photo"] for entry in scouting] == [
        f"scouting/sample-a-junction-{entry['junction_id']}-camera-{entry['pose']}.png" for entry in scouting
    ]
    assert all((samples / entry["photo"]).read_bytes().startswith(b"\x89PNG") for entry in scouting)
    assert not (samples / "sample-a.png").exists()


def test_a_photo_that_cannot_be_saved_does_not_bring_down_the_sample(tmp_path: Path) -> None:
    samples = tmp_path / "samples"
    samples.mkdir()
    (samples / "scouting").write_text("a file where the folder should be", encoding="utf-8")

    code = capture_with(tmp_path, FakeSimulator())

    report = read(samples / "sample-a.json")
    assert code == 0
    assert report["passed"]
    assert report["junction_scouting"][0]["photo_error"]
    assert (samples / "sample-a.png").is_file()
