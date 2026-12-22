from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from argos.evaluation.probe.crops import Crop, SampleError, pair_number, read_crops
from argos.evaluation.probe.ports import ImageTextScorer
from argos.evaluation.probe.report import ProbeReport, write_report

PROMPTS = ("a car with a box on the roof", "a car with an empty roof")
REQUIRED_CROPS = 100
REQUIRED_CROPS_WITH_BOX = 50
MINIMUM_VEHICLE_WIDTH_PX = 96
MINIMUM_ACCURACY = 0.85
QUESTION = "Does a box on the roof show well, and does SigLIP 2 tell it apart from an empty roof?"

Scores = Mapping[str, Sequence[float]]


def run_roof_cargo(
    scorer: ImageTextScorer,
    crops_folder: Path,
    output: Path,
    excluded_pairs: Sequence[int] = (),
    exclusion_reason: str = "",
) -> Path:
    crops = read_crops(crops_folder)
    check_sample(crops)
    kept = check_exclusion(crops, excluded_pairs, exclusion_reason)
    scores = score_crops(scorer, crops_folder, crops)
    reduced = score_crops(scorer, crops_folder, kept, [shrink_factor(crop) for crop in kept])
    primary = tally(kept, scores)
    measure: dict[str, object] = {
        **primary.summary(),
        "mistakes": list(primary.mistakes),
        "smallest_vehicle_width_px": min(crop.vehicle_width_px for crop in kept),
        "prompts": list(PROMPTS),
        "minimum_accuracy": MINIMUM_ACCURACY,
        "excluded_pairs": sorted(set(excluded_pairs)),
        "exclusion_reason": exclusion_reason,
        "comparison_all_crops": tally(crops, scores).summary(),
        "extra_reduced_to_minimum_width": {
            "note": f"extra measure, not the criterion: the same crops scaled so the vehicle is "
            f"{MINIMUM_VEHICLE_WIDTH_PX} px wide",
            **tally(kept, reduced).summary(),
        },
    }
    report = ProbeReport(
        test="t02",
        question=QUESTION,
        measure=measure,
        result=f"{primary.correct} of {len(kept)} crops correct",
        passed=primary.accuracy >= MINIMUM_ACCURACY,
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


def check_exclusion(crops: Sequence[Crop], excluded_pairs: Sequence[int], reason: str) -> list[Crop]:
    if not excluded_pairs:
        return list(crops)
    if not reason.strip():
        raise SampleError("excluded pairs need a reason, decided before the result is seen")
    unknown = set(excluded_pairs) - {pair_number(crop.file) for crop in crops}
    if unknown:
        raise SampleError(f"pairs not in the sample: {sorted(unknown)}")
    return [crop for crop in crops if pair_number(crop.file) not in set(excluded_pairs)]


def shrink_factor(crop: Crop) -> float:
    return min(1.0, MINIMUM_VEHICLE_WIDTH_PX / crop.vehicle_width_px)


def score_crops(
    scorer: ImageTextScorer, folder: Path, crops: Sequence[Crop], scales: Sequence[float] | None = None
) -> Scores:
    scored = scorer.score([folder / crop.file for crop in crops], PROMPTS, scales)
    return {crop.file: score for crop, score in zip(crops, scored, strict=True)}


@dataclass(frozen=True, slots=True)
class Tally:
    crops: int
    crops_with_box: int
    correct_with_box: int
    correct_without_box: int
    mistakes: Sequence[Mapping[str, object]]

    @property
    def correct(self) -> int:
        return self.correct_with_box + self.correct_without_box

    @property
    def accuracy(self) -> float:
        return self.correct / self.crops

    def summary(self) -> dict[str, object]:
        return {
            "crops": self.crops,
            "correct": self.correct,
            "accuracy": self.accuracy,
            "crops_with_box": self.crops_with_box,
            "correct_with_box": self.correct_with_box,
            "correct_without_box": self.correct_without_box,
            "mistake_files": [mistake["file"] for mistake in self.mistakes],
        }


def tally(crops: Sequence[Crop], scores: Scores) -> Tally:
    mistakes = [
        {
            "file": crop.file,
            "has_box": crop.has_box,
            "box_score": scores[crop.file][0],
            "empty_score": scores[crop.file][1],
        }
        for crop in crops
        if (scores[crop.file][0] > scores[crop.file][1]) != crop.has_box
    ]
    with_box = sum(1 for crop in crops if crop.has_box)
    wrong_with_box = sum(1 for mistake in mistakes if mistake["has_box"])
    return Tally(
        len(crops),
        with_box,
        with_box - wrong_with_box,
        (len(crops) - with_box) - (len(mistakes) - wrong_with_box),
        mistakes,
    )
