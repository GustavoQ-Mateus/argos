from dataclasses import asdict
from pathlib import Path

from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.report import ProbeReport, write_report

INSPECTED_MODEL = "vehicle.nissan.patrol"


def run_smoke(context: ProbeContext) -> Path:
    simulator = context.simulator
    folder = context.output / "smoke"
    folder.mkdir(parents=True, exist_ok=True)
    frame = folder / "frame.png"
    simulator.capture_frame(frame)
    measure = {
        "catalogue": asdict(simulator.catalogue()),
        "inspected_model": INSPECTED_MODEL,
        "objects_added_by_vehicle": list(simulator.objects_added_by_vehicle(INSPECTED_MODEL)),
    }
    captured = frame.is_file()
    report = ProbeReport(
        test="smoke",
        question="Does the CARLA image start headless on the machine and produce a frame?",
        measure=measure,
        result="frame captured" if captured else "no frame was written",
        passed=captured,
        versions=simulator.versions(),
    )
    return write_report(folder, report)
