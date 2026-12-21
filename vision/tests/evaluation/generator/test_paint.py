import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from tests.evaluation.generator.fake_simulator import FakeSimulator, FakeVideo

from argos.evaluation.domain.catalogue import PAINTS, Color
from argos.evaluation.domain.paint import calibration_candidates, measured_paint, paint_mask
from argos.evaluation.generator import run

DEFINITIONS = Path(__file__).resolve().parents[3] / "scenarios"
PAINTED_PIXELS = 64 * 96 - 20 * 60


def calibrate(results: Path, simulator: FakeSimulator) -> tuple[int, Any]:
    arguments = ["--run", "paint", "--host", "x", "--definitions", str(DEFINITIONS), "--output", str(results)]
    code = run.main(arguments, lambda host: simulator, lambda ffmpeg: FakeVideo)
    return code, json.loads((results / "paint" / "report.json").read_text(encoding="utf-8"))


def test_gray_and_silver_use_the_values_the_author_chose_from_the_photographs() -> None:
    assert (PAINTS[Color.GRAY], PAINTS[Color.SILVER]) == ((125, 125, 125), (200, 205, 215))


def test_brown_replaces_yellow_in_the_palette_with_the_value_the_author_chose() -> None:
    assert PAINTS[Color.BROWN] == (150, 85, 35)
    assert Color.YELLOW not in PAINTS


def test_only_the_new_colors_are_photographed_and_none_of_them_is_in_the_palette() -> None:
    candidates = calibration_candidates()

    assert Counter(item.color for item in candidates) == {Color.ORANGE: 3, Color.WHITE: 1}
    assert [item.rgb for item in candidates if item.color == Color.WHITE] == [(255, 255, 255)]
    assert not {item.rgb for item in candidates} & set(PAINTS.values())
    assert len({item.rgb for item in candidates}) == len(candidates)
    assert Color.ORANGE not in PAINTS


def test_only_vehicle_pixels_that_change_with_the_paint_are_bodywork() -> None:
    first = np.zeros((4, 4, 3), dtype=np.uint8)
    second = first.copy()
    first[:2], second[:2] = (255, 0, 255), (0, 255, 0)
    first[2], second[2] = (40, 50, 60), (45, 50, 60)
    first[3], second[3] = (255, 0, 255), (0, 255, 0)
    vehicle = np.zeros((4, 4), dtype=np.bool_)
    vehicle[:3] = True

    mask = paint_mask(first, second, vehicle)

    assert mask[:2].all()
    assert not mask[2:].any()


def test_the_measured_color_ignores_the_darkest_and_the_brightest_bodywork() -> None:
    picture = np.full((10, 10, 3), (90, 100, 110), dtype=np.uint8)
    picture[0] = (255, 255, 255)
    picture[1] = (0, 0, 0)

    measure = measured_paint(picture, np.ones((10, 10), dtype=np.bool_))

    assert (measure.median, measure.darker, measure.lighter) == ((90, 100, 110),) * 3
    assert measure.pixels == 100


def test_the_calibration_photographs_both_suvs_in_every_candidate_under_both_weathers(tmp_path: Path) -> None:
    simulator = FakeSimulator()

    code, report = calibrate(tmp_path, simulator)

    assert (code, report["passed"]) == (0, True)
    measurements = report["measurements"]
    assert len(measurements) == 2 * 2 * len(calibration_candidates())
    assert {(item["weather"], item["model"]) for item in measurements} == {
        (weather, model) for weather in ("sunny", "cloudy") for model in ("vehicle.nissan.patrol", "vehicle.kia.niro")
    }
    for item in measurements:
        assert item["median"] == item["rgb"]
        assert item["pixels"] == PAINTED_PIXELS
        assert item["road_median"] == [0, 0, 0]
        assert (tmp_path / "paint" / item["file"]).is_file()
    assert [view.profile for view in simulator.views] == ["AutomotiveHDRClean", "AutomotiveHDRClean"]


def test_a_model_that_cannot_be_photographed_is_recorded_and_the_other_goes_on(tmp_path: Path) -> None:
    code, report = calibrate(tmp_path, FakeSimulator(unavailable_model="vehicle.kia.niro"))

    assert (code, report["passed"]) == (1, False)
    assert {item["model"] for item in report["measurements"]} == {"vehicle.nissan.patrol"}
    assert [(item["weather"], item["model"]) for item in report["errors"]] == [
        ("sunny", "vehicle.kia.niro"),
        ("cloudy", "vehicle.kia.niro"),
    ]


def test_a_simulator_lost_after_the_first_weather_keeps_what_was_measured(tmp_path: Path) -> None:
    code, report = calibrate(tmp_path, FakeSimulator(recordings_before_failure=1))

    assert (code, report["passed"]) == (1, False)
    assert {item["weather"] for item in report["measurements"]} == {"sunny"}
    assert report["problems"] == ["every model in cloudy: the simulator is gone"]
