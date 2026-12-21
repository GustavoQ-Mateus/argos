import argparse
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from argos.evaluation.domain.scenario import load_definition
from argos.evaluation.domain.views import SAMPLE_VARIANTS
from argos.evaluation.generator.generate import generate_scenario
from argos.evaluation.generator.paint import capture_paint
from argos.evaluation.generator.ports import OpenVideo, Simulator
from argos.evaluation.generator.samples import capture_samples
from argos.evaluation.process_exit import run_and_exit

CARLA_PORT = 2000
CONNECT_DEADLINE_SECONDS = 900
SAMPLES_RUN = "samples"
PAINT_RUN = "paint"
REJECTED_EXIT_CODE = 2


def parse(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generates one scenario, the showcase samples or the paint calibration, in CARLA"
    )
    parser.add_argument("--run", required=True, help=f"a scenario id, {SAMPLES_RUN} or {PAINT_RUN}")
    parser.add_argument("--host", required=True)
    parser.add_argument("--definitions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ffmpeg", type=Path, help="the FFmpeg executable, needed to write the video")
    return parser.parse_args(arguments)


def connect(host: str) -> Simulator:
    from argos.evaluation.adapters.carla_scenario import CarlaScenarioSimulator

    return CarlaScenarioSimulator.connect(host, CARLA_PORT, CONNECT_DEADLINE_SECONDS)


def video_opener(executable: Path | None) -> OpenVideo:
    from argos.evaluation.adapters.ffmpeg_sink import VideoSink, require_encoder

    if executable is None:
        raise ValueError("--ffmpeg is needed to write the video")
    require_encoder(executable)

    def open_video(destination: Path, width: int, height: int, frames_per_second: int) -> VideoSink:
        return VideoSink(executable, destination, width, height, frames_per_second)

    return open_video


def keep_code(code: int) -> int:
    return code


def exit_code(reports: Sequence[Mapping[str, object]]) -> int:
    if all(report["passed"] for report in reports):
        return 0
    broke = any(report.get("error") or report.get("errors") for report in reports)
    return 1 if broke else REJECTED_EXIT_CODE


def main(
    arguments: Sequence[str],
    connector: Callable[[str], Simulator] = connect,
    opener: Callable[[Path | None], OpenVideo] = video_opener,
    finish: Callable[[int], int] = keep_code,
) -> int:
    options = parse(arguments)
    if options.run == SAMPLES_RUN:
        simulator = connector(options.host)
        reports = capture_samples(SAMPLE_VARIANTS, simulator, options.output)
    elif options.run == PAINT_RUN:
        reports = [capture_paint(connector(options.host), options.output)]
    else:
        definition = load_definition(options.definitions / f"{options.run}.json")
        open_video = opener(options.ffmpeg)
        reports = [generate_scenario(definition, connector(options.host), open_video, options.output)]
    for report in reports:
        print(f"{options.run}: passed {report['passed']} {report.get('problems', '')}", flush=True)
    return finish(exit_code(reports))


if __name__ == "__main__":
    run_and_exit(sys.argv[1:], main)
