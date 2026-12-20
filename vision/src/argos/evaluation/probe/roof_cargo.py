from collections.abc import Sequence
from pathlib import Path

from argos.evaluation.probe.crops import Crop, SampleError, read_crops
from argos.evaluation.probe.ports import ImageTextScorer
from argos.evaluation.probe.report import ProbeReport, write_report

PROMPTS = ("a car with a box on the roof", "a car with an empty roof")
REQUIRED_CROPS = 100
REQUIRED_CROPS_WITH_BOX = 50
MINIMUM_VEHICLE_WIDTH_PX = 96
MINIMUM_CORRECT_CROPS = 85
QUESTION = "Does a box on the roof show well, and does SigLIP 2 tell it apart from an empty roof?"


def run_roof_cargo(scorer: ImageTextScorer, crops_folder: Path, output: Path) -> Path:
    crops = read_crops(crops_folder)
    check_sample(crops)
    scores = scorer.score([crops_folder / crop.file for crop in crops], PROMPTS)
    mistakes = [
        {"file": crop.file, "has_box": crop.has_box, "box_score": box, "empty_score": empty}
        for crop, (box, empty) in zip(crops, scores, strict=True)
        if (box > empty) != crop.has_box
    ]
    correct = len(crops) - len(mistakes)
    wrong_with_box = sum(1 for mistake in mistakes if mistake["has_box"])
    measure: dict[str, object] = {
        "crops": len(crops),
        "accuracy": correct / len(crops),
        "correct_with_box": REQUIRED_CROPS_WITH_BOX - wrong_with_box,
        "correct_without_box": correct - (REQUIRED_CROPS_WITH_BOX - wrong_with_box),
        "smallest_vehicle_width_px": min(crop.vehicle_width_px for crop in crops),
        "prompts": list(PROMPTS),
        "mistakes": mistakes,
    }
    report = ProbeReport(
        test="t02",
        question=QUESTION,
        measure=measure,
        result=f"{correct} of {len(crops)} crops correct",
        passed=correct >= MINIMUM_CORRECT_CROPS,
        versions=scorer.versions(),
    )
    return write_report(output / "t02", report)


def check_sample(crops: Sequence[Crop]) -> None:
    with_box = sum(1 for crop in crops if crop.has_box)
    if len(crops) != REQUIRED_CROPS or with_box != REQUIRED_CROPS_WITH_BOX:
        raise SampleError(
            f"the test needs {REQUIRED_CROPS} crops with {REQUIRED_CROPS_WITH_BOX} with a box, "
            f"got {len(crops)} with {with_box}"
        )
    narrow = [crop.file for crop in crops if crop.vehicle_width_px < MINIMUM_VEHICLE_WIDTH_PX]
    if narrow:
        raise SampleError(f"vehicles narrower than {MINIMUM_VEHICLE_WIDTH_PX} pixels: {', '.join(narrow)}")
