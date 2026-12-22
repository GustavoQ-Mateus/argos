import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from argos.evaluation.probe.classify import main
from argos.evaluation.probe.crops import SampleError
from argos.evaluation.probe.roof_cargo import PROMPTS, run_roof_cargo

BOX_SCORES = [0.9, 0.1]
EMPTY_SCORES = [0.1, 0.9]


class FakeScorer:
    def __init__(self, wrong: int = 0) -> None:
        self.wrong = wrong
        self.asked: list[tuple[list[str], list[str]]] = []
        self.scales: list[Sequence[float] | None] = []

    def versions(self) -> Mapping[str, str]:
        return {"model": "fake"}

    def score(
        self, images: Sequence[Path], texts: Sequence[str], scales: Sequence[float] | None = None
    ) -> Sequence[Sequence[float]]:
        self.asked.append(([image.name for image in images], list(texts)))
        self.scales.append(scales)
        scores: list[list[float]] = []
        for position, image in enumerate(images):
            has_box = image.name.startswith("box")
            if position < self.wrong:
                has_box = not has_box
            scores.append(BOX_SCORES if has_box else EMPTY_SCORES)
        return scores


def write_crops(folder: Path, with_box: int = 50, without_box: int = 50, width: int = 120) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    crops = [{"file": f"box-{index}.png", "has_box": True, "vehicle_width_px": width} for index in range(with_box)]
    crops += [
        {"file": f"empty-{index}.png", "has_box": False, "vehicle_width_px": width} for index in range(without_box)
    ]
    for crop in crops:
        (folder / str(crop["file"])).write_bytes(b"")
    (folder / "crops.json").write_text(json.dumps({"crops": crops}), encoding="utf-8")
    return folder


def report_of(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(("wrong", "passed"), [(0, True), (15, True), (16, False)])
def test_the_test_passes_from_85_correct_crops_out_of_100(tmp_path: Path, wrong: int, passed: bool) -> None:
    crops = write_crops(tmp_path / "crops")

    report = report_of(run_roof_cargo(FakeScorer(wrong), crops, tmp_path / "out"))

    assert report["passed"] is passed
    assert report["result"] == f"{100 - wrong} of 100 crops correct"


def test_each_crop_is_scored_against_the_two_fixed_prompts(tmp_path: Path) -> None:
    scorer = FakeScorer()

    run_roof_cargo(scorer, write_crops(tmp_path / "crops"), tmp_path / "out")

    images, texts = scorer.asked[0]
    assert len(images) == 100
    assert texts == ["a car with a box on the roof", "a car with an empty roof"] == list(PROMPTS)


def test_the_report_counts_each_class_and_names_the_mistakes(tmp_path: Path) -> None:
    report = report_of(run_roof_cargo(FakeScorer(wrong=2), write_crops(tmp_path / "crops"), tmp_path / "out"))

    measure = report["measure"]
    assert measure["correct_with_box"] == 48
    assert measure["correct_without_box"] == 50
    assert measure["accuracy"] == pytest.approx(0.98)
    assert [mistake["file"] for mistake in measure["mistakes"]] == ["box-0.png", "box-1.png"]
    assert report["versions"] == {"model": "fake"}


@pytest.mark.parametrize(("with_box", "without_box"), [(49, 50), (51, 49), (0, 100)])
def test_a_sample_that_is_not_half_and_half_is_refused(tmp_path: Path, with_box: int, without_box: int) -> None:
    crops = write_crops(tmp_path / "crops", with_box, without_box)
    scorer = FakeScorer()

    with pytest.raises(SampleError):
        run_roof_cargo(scorer, crops, tmp_path / "out")

    assert scorer.asked == []


def test_a_vehicle_narrower_than_96_pixels_is_refused_by_name(tmp_path: Path) -> None:
    crops = write_crops(tmp_path / "crops", width=95)

    with pytest.raises(SampleError, match=r"box-0\.png"):
        run_roof_cargo(FakeScorer(), crops, tmp_path / "out")


@pytest.mark.parametrize("name", ["../outside.png", "nested/inside.png", "missing.png"])
def test_a_crop_outside_the_folder_or_missing_is_refused(tmp_path: Path, name: str) -> None:
    folder = write_crops(tmp_path / "crops")
    index = json.loads((folder / "crops.json").read_text(encoding="utf-8"))
    index["crops"][0]["file"] = name
    (folder / "crops.json").write_text(json.dumps(index), encoding="utf-8")

    with pytest.raises(SampleError):
        run_roof_cargo(FakeScorer(), folder, tmp_path / "out")


@pytest.mark.parametrize("content", ["", "[]", '{"crops": [{"file": "a.png"}]}', '{"crops": "a.png"}'])
def test_an_index_that_cannot_be_read_is_refused(tmp_path: Path, content: str) -> None:
    (tmp_path / "crops.json").write_text(content, encoding="utf-8")

    with pytest.raises(SampleError):
        run_roof_cargo(FakeScorer(), tmp_path, tmp_path / "out")


def test_the_program_writes_the_report_with_the_scorer_it_is_given(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    crops = write_crops(tmp_path / "crops")
    arguments = ["--crops", str(crops), "--output", str(tmp_path / "out"), "--models", str(tmp_path / "models")]

    code = main(arguments, loader=lambda models: FakeScorer())

    assert code == 0
    assert (tmp_path / "out" / "t02" / "report.json").is_file()
    assert "report.json" in capsys.readouterr().out


def test_the_program_fails_with_the_reason_when_the_sample_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    crops = write_crops(tmp_path / "crops", with_box=1, without_box=1)
    arguments = ["--crops", str(crops), "--output", str(tmp_path / "out"), "--models", str(tmp_path / "models")]

    code = main(arguments, loader=lambda models: FakeScorer())

    assert code == 1
    assert "100 crops" in capsys.readouterr().err


def test_excluded_pairs_leave_the_sample_and_the_comparison_keeps_all_crops(tmp_path: Path) -> None:
    crops = write_crops(tmp_path / "crops")

    path = run_roof_cargo(FakeScorer(), crops, tmp_path / "out", [3, 4], "the empty shot had no vehicle")
    measure = report_of(path)["measure"]

    assert measure["crops"] == 96
    assert measure["crops_with_box"] == 48
    assert measure["excluded_pairs"] == [3, 4]
    assert measure["exclusion_reason"] == "the empty shot had no vehicle"
    assert measure["comparison_all_crops"]["crops"] == 100


@pytest.mark.parametrize(("wrong", "passed"), [(16, True), (17, False)])
def test_the_criterion_is_85_percent_of_the_crops_that_were_kept(tmp_path: Path, wrong: int, passed: bool) -> None:
    crops = write_crops(tmp_path / "crops")

    report = report_of(run_roof_cargo(FakeScorer(wrong), crops, tmp_path / "out", [3, 4], "defective shots"))

    assert report["passed"] is passed


def test_excluded_pairs_need_a_reason(tmp_path: Path) -> None:
    crops = write_crops(tmp_path / "crops")

    with pytest.raises(SampleError, match="reason"):
        run_roof_cargo(FakeScorer(), crops, tmp_path / "out", [3], "  ")


def test_an_excluded_pair_that_is_not_in_the_sample_is_refused(tmp_path: Path) -> None:
    crops = write_crops(tmp_path / "crops")

    with pytest.raises(SampleError, match="99"):
        run_roof_cargo(FakeScorer(), crops, tmp_path / "out", [99], "defective shots")


def test_the_extra_measure_scales_each_vehicle_down_to_96_pixels(tmp_path: Path) -> None:
    scorer = FakeScorer()
    crops = write_crops(tmp_path / "crops", width=240)

    measure = report_of(run_roof_cargo(scorer, crops, tmp_path / "out"))["measure"]

    assert scorer.scales[0] is None
    assert scorer.scales[1] == [0.4] * 100
    assert measure["extra_reduced_to_minimum_width"]["crops"] == 100


def test_a_vehicle_already_at_the_minimum_width_is_not_scaled_up(tmp_path: Path) -> None:
    scorer = FakeScorer()

    run_roof_cargo(scorer, write_crops(tmp_path / "crops", width=96), tmp_path / "out")

    assert scorer.scales[1] == [1.0] * 100
