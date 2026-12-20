from pathlib import Path

from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.report import ProbeReport, write_report


def run_factory_plates(context: ProbeContext) -> Path:
    simulator = context.simulator
    models = sorted(simulator.models_with_four_wheels())
    images = context.output / "t06" / "images"
    views = {model: list(simulator.capture_plate_views(model, images)) for model in models}
    report = ProbeReport(
        test="t06",
        question="Can the plates that come on the vehicles be taken for real ones?",
        measure={"models": models, "views": views, "judged": False},
        result=f"{len(models)} models photographed, awaiting the visual review",
        passed=False,
        versions=simulator.versions(),
    )
    return write_report(context.output / "t06", report)
