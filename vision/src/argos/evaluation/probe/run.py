import argparse
import os
import sys
import traceback
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn

from argos.evaluation.probe.appearance_trials import run_appearance, run_plates
from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.factory_plates import run_factory_plates
from argos.evaluation.probe.ports import ProbeSimulator, VideoTool
from argos.evaluation.probe.recording import run_recording
from argos.evaluation.probe.repeat import run_repeat
from argos.evaluation.probe.report import ProbeReport, write_report
from argos.evaluation.probe.roof_capture import run_roof_capture
from argos.evaluation.probe.smoke import run_smoke

CARLA_PORT = 2000
CONNECT_DEADLINE_SECONDS = 900
PROBES: dict[str, Callable[[ProbeContext], Path]] = {
    "smoke": run_smoke,
    "t01": run_recording,
    "t02": run_roof_capture,
    "t03": run_plates,
    "t04": run_appearance,
    "t05": run_repeat,
    "t06": run_factory_plates,
}


def parse(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Runs one CARLA probe against a running server")
    parser.add_argument("--test", choices=sorted(PROBES), required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", type=Path, help="the FFmpeg executable, needed by t01")
    return parser.parse_args(arguments)


def connect(host: str) -> ProbeSimulator:
    from argos.evaluation.adapters.carla_simulation import CarlaSimulation

    return CarlaSimulation.connect(host, CARLA_PORT, CONNECT_DEADLINE_SECONDS)


def open_video(executable: Path | None) -> VideoTool | None:
    if executable is None:
        return None
    from argos.evaluation.adapters.ffmpeg_video import FfmpegVideo

    return FfmpegVideo(executable)


def keep_code(code: int) -> int:
    return code


def main(
    arguments: Sequence[str],
    connector: Callable[[str], ProbeSimulator] = connect,
    video_opener: Callable[[Path | None], VideoTool | None] = open_video,
    finish: Callable[[int], int] = keep_code,
) -> int:
    options = parse(arguments)
    simulator = connector(options.host)
    context = ProbeContext(simulator, options.output, video_opener(options.ffmpeg))
    try:
        report = PROBES[options.test](context)
    except Exception as error:
        failed = ProbeReport(
            test=options.test,
            question="the probe stopped with an error",
            measure={"error_type": type(error).__name__, "error": str(error)},
            result="error",
            passed=False,
            versions=simulator.versions(),
        )
        report = write_report(options.output / options.test, failed)
        print(f"{options.test} failed: {type(error).__name__}", file=sys.stderr)
        print(f"wrote {report.name} for {options.test}")
        return finish(1)
    print(f"wrote {report.name} for {options.test}")
    return finish(0)


def exit_without_teardown(code: int) -> NoReturn:
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)


def run_and_exit(arguments: Sequence[str], entry: Callable[..., int] = main) -> NoReturn:
    try:
        code = entry(arguments, finish=exit_without_teardown)
    except Exception:
        traceback.print_exc()
        exit_without_teardown(1)
    exit_without_teardown(code)


if __name__ == "__main__":
    run_and_exit(sys.argv[1:])
