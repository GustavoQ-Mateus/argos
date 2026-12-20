import tempfile
import time
from pathlib import Path

from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.ports import ProbeSimulator, VideoTool
from argos.evaluation.probe.report import ProbeReport, write_report
from argos.evaluation.probe.video import check_build

SCENARIO_SECONDS = 60.0
FRAMES_PER_SECOND = 10
FRAME_SIZE = "1920x1080"
CAMERA_STEPS = (8, 4, 2)
PASSING_RATIO = 5.0
WALL_LIMIT_RATIO = 10.0
QUESTION = "How long does it take to record 8 cameras at 1080p and 10 frames per second?"


class DiscardingSink:
    def write(self, camera: int, frame: bytes) -> None:
        return None

    def finish(self) -> None:
        return None


def run_recording(context: ProbeContext) -> Path:
    simulator, video = context.simulator, context.video
    folder = context.output / "t01"
    if video is None:
        return write_report(folder, failure(simulator, {}, "no FFmpeg executable was given"))
    info = video.build_info()
    problems = check_build(info.version_text, info.encoders_text)
    measure: dict[str, object] = {
        "ffmpeg_version": info.version_text.splitlines()[0] if info.version_text else "",
        "ffmpeg_configuration": next((line for line in info.version_text.splitlines() if "configuration" in line), ""),
        "encoder_flags": list(info.command_flags),
        "scenario_seconds": SCENARIO_SECONDS,
        "frames_per_second": FRAMES_PER_SECOND,
        "frame_size": FRAME_SIZE,
        "passing_ratio": PASSING_RATIO,
    }
    if problems:
        return write_report(folder, failure(simulator, measure, "; ".join(problems)))
    attempts: list[dict[str, object]] = []
    for cameras in CAMERA_STEPS:
        attempt = measure_cameras(simulator, video, cameras)
        attempts.append(attempt)
        if ratio_of(attempt) <= PASSING_RATIO:
            break
    measure["attempts"] = attempts
    first, last = attempts[0], attempts[-1]
    passed = ratio_of(first) <= PASSING_RATIO
    result = (
        f"{first['cameras']} cameras recorded in {ratio_of(first):.2f} times the scenario duration"
        if passed
        else f"{first['cameras']} cameras took {ratio_of(first):.2f} times the scenario duration; "
        f"{last['cameras']} cameras took {ratio_of(last):.2f}"
    )
    return write_report(folder, ProbeReport("t01", QUESTION, measure, result, passed, simulator.versions()))


def measure_cameras(simulator: ProbeSimulator, video: VideoTool, cameras: int) -> dict[str, object]:
    limit = SCENARIO_SECONDS * WALL_LIMIT_RATIO
    simulated = simulator.record_scenario(cameras, SCENARIO_SECONDS, DiscardingSink(), limit)
    with tempfile.TemporaryDirectory() as temporary:
        sink = video.open_sink(cameras, Path(temporary))
        recorded = simulator.record_scenario(cameras, SCENARIO_SECONDS, sink, limit)
        finishing = time.perf_counter()
        sink.finish()
        wall = recorded.wall_seconds + time.perf_counter() - finishing
        sizes = dict(sink.output_sizes())
        blocked = sink.blocked_seconds
    return {
        "cameras": cameras,
        "simulation_only_seconds": simulated.wall_seconds,
        "simulation_only_ratio": simulated.wall_seconds / SCENARIO_SECONDS,
        "recorded_seconds": wall,
        "recorded_ratio": wall / SCENARIO_SECONDS,
        "seconds_blocked_on_encoder": blocked,
        "frames_per_camera": recorded.frames_per_camera,
        "missed_frames": recorded.missed_frames,
        "aborted": simulated.aborted or recorded.aborted,
        "output_bytes": sizes,
    }


def ratio_of(attempt: dict[str, object]) -> float:
    ratio = attempt["recorded_ratio"]
    aborted = attempt["aborted"]
    return float("inf") if aborted or not isinstance(ratio, float) else ratio


def failure(simulator: ProbeSimulator, measure: dict[str, object], reason: str) -> ProbeReport:
    return ProbeReport("t01", QUESTION, measure, reason, False, simulator.versions())
