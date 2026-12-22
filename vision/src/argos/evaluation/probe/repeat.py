import math
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.positions import Frame, compare_runs
from argos.evaluation.probe.report import ProbeReport, write_report

SEED = 20260101
CONTROL_SEED = 20260102
SCENARIO_SECONDS = 30.0
VEHICLES = 20
TOLERANCE_METERS = 0.10
QUESTION = "Does the same seed repeat the routes?"


def run_repeat(context: ProbeContext) -> Path:
    simulator = context.simulator
    first = simulator.drive_traffic(SEED, SCENARIO_SECONDS, VEHICLES)
    second = simulator.drive_traffic(SEED, SCENARIO_SECONDS, VEHICLES)
    control = simulator.drive_traffic(CONTROL_SEED, SCENARIO_SECONDS, VEHICLES)
    repeated = compare_runs(first.frames, second.frames, TOLERANCE_METERS)
    different = compare_runs(first.frames, control.frames, TOLERANCE_METERS)
    passed = repeated.same_shape and repeated.frames_over_tolerance == 0 and repeated.frames_compared > 0
    report = ProbeReport(
        test="t05",
        question=QUESTION,
        measure={
            "seed": SEED,
            "vehicles": VEHICLES,
            "scenario_seconds": SCENARIO_SECONDS,
            "tolerance_meters": TOLERANCE_METERS,
            "deterministic_collisions": first.deterministic_collisions,
            "largest_displacement_meters": largest_displacement(first.frames),
            "same_seed": asdict(repeated),
            "other_seed_control": asdict(different),
        },
        result=f"largest difference {repeated.largest_difference_meters:.3f} m in {repeated.frames_compared} frames",
        passed=passed,
        versions=simulator.versions(),
    )
    return write_report(context.output / "t05", report)


def largest_displacement(frames: Sequence[Frame]) -> float:
    if not frames:
        return 0.0
    return max((math.dist(start, end) for start, end in zip(frames[0], frames[-1], strict=False)), default=0.0)
