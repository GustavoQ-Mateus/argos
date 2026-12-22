import time
import traceback
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from argos.evaluation.domain.acceptance import (
    MINIMUM_WIDTH_PIXELS,
    cargo_placement,
    check_scenario,
    frames_with_unclaimed_vehicles,
    problems_without_visibility,
)
from argos.evaluation.domain.ground_truth import CargoFit, Observation, VehicleSolid, observe
from argos.evaluation.domain.junction import clear_the_lane
from argos.evaluation.domain.planner import ScenarioPlan, plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage
from argos.evaluation.domain.views import view_for
from argos.evaluation.generator.alone import (
    MAXIMUM_HIDDEN_MEASUREMENTS,
    compare_with_the_vehicle_alone,
    measure_hidden_vehicles,
    measurements_needed,
    pick_candidates,
)
from argos.evaluation.generator.cargo_check import check_the_cargo
from argos.evaluation.generator.junction import NO_JUNCTION, frame_the_junction
from argos.evaluation.generator.ports import OpenVideo, Recording, Simulator, VideoWriter
from argos.evaluation.generator.records import (
    GROUND_TRUTH_NAME,
    REPORT_NAME,
    VIDEO_NAME,
    ground_truth_document,
    save_sensors,
    scenario_folder,
    write_json,
)
from argos.evaluation.generator.stopwatch import Stopwatch

SENSOR_SAMPLE_SHARES = (0.25, 0.5, 0.75)
MAXIMUM_FRAMES_AWAITING_GROUND_TRUTH = 4
SHOWCASE_NOT_MEASURED = "the showcase scenario is in no metric, so no vehicle is measured alone"


def record_frames(
    recording: Recording, video: VideoWriter, folder: Path, expected_frames: int, watch: Stopwatch
) -> tuple[list[Observation], list[tuple[VehicleSolid, ...]]]:
    kept = {int(expected_frames * share) for share in SENSOR_SAMPLE_SHARES}
    frames: list[Observation] = []
    solids: list[tuple[VehicleSolid, ...]] = []
    awaiting: deque[Future[Observation]] = deque()

    def collect_until(remaining: int) -> None:
        with watch.measure("waiting_for_ground_truth"):
            while len(awaiting) > remaining:
                frames.append(awaiting.popleft().result())

    with ThreadPoolExecutor(max_workers=1) as worker:
        try:
            for index, shot in enumerate(watch.each("simulator", recording.shots())):
                with watch.measure("video"):
                    video.write(shot.bgra)
                awaiting.append(
                    worker.submit(observe, shot.sensors, recording.camera, shot.vehicles, MINIMUM_WIDTH_PIXELS)
                )
                solids.append(shot.vehicles)
                collect_until(MAXIMUM_FRAMES_AWAITING_GROUND_TRUTH)
                if index in kept:
                    with watch.measure("sensor_samples"):
                        save_sensors(folder / "sensors" / f"frame-{index:04d}.npz", shot)
        finally:
            with watch.measure("video"):
                video.finish()
        collect_until(0)
    return frames, solids


def check_visible_shares(
    recording: Recording, observations: list[Observation], solids: list[tuple[VehicleSolid, ...]]
) -> dict[str, object]:
    checks: list[dict[str, object]] = []
    try:
        annotations = [observation.annotations for observation in observations]
        for candidate in pick_candidates(annotations, solids):
            checks.append(compare_with_the_vehicle_alone(recording, candidate))
    except Exception as error:
        traceback.print_exc()
        return {"alone_checks": checks, "alone_check_error": str(error)}
    return {"alone_checks": checks}


def cargo_report(plan: ScenarioPlan, fits: Sequence[CargoFit]) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for vehicle in plan.vehicles:
        placement = None if vehicle.cargo is None else cargo_placement(fits, vehicle.identity)
        if placement is None:
            continue
        entries.append(
            {
                "identity": vehicle.identity,
                "prop": vehicle.cargo,
                "share_inside_box": round(placement.share_inside_box, 4),
                "roof_gap_meters": round(placement.roof_gap_meters, 3),
                "height_share": round(placement.height_share, 3),
            }
        )
    return entries


def refusal_before_recording(
    definition: ScenarioDefinition,
    problems: list[str],
    recording: Recording,
    simulator: Simulator,
    wall_seconds: float,
    seconds_by_step: Mapping[str, float],
) -> dict[str, object]:
    return {
        "scenario": definition.id,
        "usage": definition.usage,
        "seed": definition.seed,
        "weather": definition.weather,
        "passed": False,
        "problems": problems,
        "wall_seconds": round(wall_seconds, 1),
        "seconds_by_step": dict(seconds_by_step),
        "recording": dict(recording.details),
        "versions": dict(simulator.versions()),
    }


def generate_scenario(
    definition: ScenarioDefinition,
    simulator: Simulator,
    open_video: OpenVideo,
    results: Path,
    clock: Callable[[], float] = time.monotonic,
) -> Mapping[str, object]:
    folder = scenario_folder(results, definition.id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / REPORT_NAME).unlink(missing_ok=True)
    view = view_for(definition)
    plan = plan_scenario(definition)
    if view.junction is not None:
        plan = clear_the_lane(plan)
    started = clock()
    watch = Stopwatch(clock)
    with simulator.record(plan, view) as recording:
        setup_seconds = round(clock() - started, 1)
        junction_report: dict[str, object] = {}
        if view.junction is not None:
            with watch.measure("junction"):
                framing = frame_the_junction(recording, plan, view.junction)
            junction_report = {"junction_scouting": framing.scouting}
            if framing.found is None:
                steps = {"setup": setup_seconds} | watch.seconds
                report = refusal_before_recording(
                    definition, [NO_JUNCTION], recording, simulator, clock() - started, steps
                )
                write_json(folder / REPORT_NAME, report | junction_report)
                return report | junction_report
        with watch.measure("cargo_check"):
            tried = check_the_cargo(recording, plan)
        if tried.problems:
            steps = {"setup": setup_seconds} | watch.seconds
            report = refusal_before_recording(
                definition, tried.problems, recording, simulator, clock() - started, steps
            )
            report |= {"cargo_check": tried.entries, **junction_report}
            write_json(folder / REPORT_NAME, report)
            return report
        camera = recording.camera
        video = open_video(folder / VIDEO_NAME, camera.width, camera.height, definition.frames_per_second)
        expected = definition.duration_seconds * definition.frames_per_second
        observations, solids = record_frames(recording, video, folder, expected, watch)
        with watch.measure("alone_checks"):
            visible_share_checks = check_visible_shares(recording, observations, solids)
        unclaimed = [observation.unclaimed_pixels for observation in observations]
        fits = [fit for observation in observations for fit in observation.cargo_fits]
        traffic = recording.traffic
        frames = [observation.annotations for observation in observations]
        refusals = problems_without_visibility(plan, len(frames), unclaimed, fits, traffic)
        measures_hidden_vehicles = definition.usage != Usage.SHOWCASE
        needed = measurements_needed(frames, solids) if measures_hidden_vehicles else 0
        if not refusals and needed > MAXIMUM_HIDDEN_MEASUREMENTS:
            refusals = [
                f"{needed} vehicle positions would have to be measured alone, "
                f"more than the limit of {MAXIMUM_HIDDEN_MEASUREMENTS}"
            ]
        measured: list[dict[str, object]] = []
        if measures_hidden_vehicles and not refusals:
            with watch.measure("hidden_vehicles"):
                frames, measured = measure_hidden_vehicles(recording, frames, solids)
            observations = [
                replace(observation, annotations=annotations)
                for observation, annotations in zip(observations, frames, strict=True)
            ]
        problems = refusals or check_scenario(plan, frames, camera.width, unclaimed, fits, traffic)
        write_json(folder / GROUND_TRUTH_NAME, ground_truth_document(plan, camera, observations))
        report: dict[str, object] = {
            "scenario": definition.id,
            "usage": definition.usage,
            "seed": definition.seed,
            "weather": definition.weather,
            "passed": not problems,
            "problems": problems,
            "frames": len(frames),
            "frames_with_unclaimed_vehicles": frames_with_unclaimed_vehicles(unclaimed),
            "largest_unclaimed_vehicle_pixels": max(unclaimed, default=0),
            "wall_seconds": round(clock() - started, 1),
            "seconds_by_step": {"setup": setup_seconds} | watch.seconds,
            "cargo": cargo_report(plan, fits),
            "cargo_check": tried.entries,
            "frames_measured_alone": measured,
            "visible_shares_were_measured": measures_hidden_vehicles and not refusals,
            **({} if measures_hidden_vehicles else {"visible_shares_not_measured_reason": SHOWCASE_NOT_MEASURED}),
            **visible_share_checks,
            **junction_report,
            "view": {"profile": view.profile, "spot_offset": view.spot_offset},
            "recording": dict(recording.details),
            "versions": dict(simulator.versions()),
        }
        write_json(folder / REPORT_NAME, report)
    return report
