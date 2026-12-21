import time
from collections.abc import Callable, Mapping
from pathlib import Path

from argos.evaluation.domain.acceptance import MINIMUM_WIDTH_PIXELS, check_scenario, frames_with_unclaimed_vehicles
from argos.evaluation.domain.ground_truth import Observation, observe
from argos.evaluation.domain.planner import plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition
from argos.evaluation.domain.views import view_for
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

SENSOR_SAMPLE_SHARES = (0.25, 0.5, 0.75)


def record_frames(recording: Recording, video: VideoWriter, folder: Path, expected_frames: int) -> list[Observation]:
    kept = {int(expected_frames * share) for share in SENSOR_SAMPLE_SHARES}
    frames: list[Observation] = []
    try:
        for index, shot in enumerate(recording.shots()):
            video.write(shot.bgra)
            frames.append(observe(shot.sensors, recording.camera, shot.vehicles, MINIMUM_WIDTH_PIXELS))
            if index in kept:
                save_sensors(folder / "sensors" / f"frame-{index:04d}.npz", shot)
    finally:
        video.finish()
    return frames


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
    plan = plan_scenario(definition)
    view = view_for(definition)
    started = clock()
    with simulator.record(plan, view) as recording:
        camera = recording.camera
        video = open_video(folder / VIDEO_NAME, camera.width, camera.height, definition.frames_per_second)
        expected = definition.duration_seconds * definition.frames_per_second
        observations = record_frames(recording, video, folder, expected)
        frames = [observation.annotations for observation in observations]
        unclaimed = [observation.unclaimed_pixels for observation in observations]
        problems = check_scenario(plan, frames, camera.width, unclaimed)
        write_json(folder / GROUND_TRUTH_NAME, ground_truth_document(plan, camera, frames))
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
            "view": {"profile": view.profile, "spot_offset": view.spot_offset},
            "recording": dict(recording.details),
            "versions": dict(simulator.versions()),
        }
        write_json(folder / REPORT_NAME, report)
    return report
