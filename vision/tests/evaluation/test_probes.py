import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from tests.evaluation.support import FakeSimulator, FakeVideo

from argos.evaluation.probe.appearance_trials import run_appearance, run_plates
from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.factory_plates import run_factory_plates
from argos.evaluation.probe.ports import RoofCapture
from argos.evaluation.probe.recording import run_recording
from argos.evaluation.probe.repeat import run_repeat
from argos.evaluation.probe.roof_capture import ROOF_PROPS, run_roof_capture


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def context(tmp_path: Path, simulator: FakeSimulator, video: FakeVideo | None = None) -> ProbeContext:
    return ProbeContext(simulator, tmp_path, video)


def test_t01_passes_when_eight_cameras_take_up_to_five_times_the_scenario(tmp_path: Path) -> None:
    simulator = FakeSimulator(recording_seconds=290.0)

    report = read(run_recording(context(tmp_path, simulator, FakeVideo())))

    assert report["passed"] is True
    assert simulator.recorded == [8, 8]
    assert report["measure"]["attempts"][0]["seconds_blocked_on_encoder"] == 12.5


def test_t01_repeats_with_fewer_cameras_when_eight_are_too_slow(tmp_path: Path) -> None:
    simulator = FakeSimulator(recording_seconds=900.0)

    report = read(run_recording(context(tmp_path, simulator, FakeVideo())))

    assert report["passed"] is False
    assert simulator.recorded == [8, 8, 4, 4, 2, 2]
    assert [attempt["cameras"] for attempt in report["measure"]["attempts"]] == [8, 4, 2]


def test_t01_refuses_a_build_with_gpl_and_records_the_reason(tmp_path: Path) -> None:
    video = FakeVideo(version="ffmpeg\nconfiguration: --enable-gpl --enable-libx264")

    report = read(run_recording(context(tmp_path, FakeSimulator(), video)))

    assert report["passed"] is False
    assert "--enable-gpl" in report["result"]


def test_t01_refuses_a_build_without_the_vp9_encoder(tmp_path: Path) -> None:
    report = read(run_recording(context(tmp_path, FakeSimulator(), FakeVideo(encoders=" V....D libx264"))))

    assert report["passed"] is False
    assert "libvpx-vp9" in report["result"]


def test_t01_fails_without_an_ffmpeg_executable(tmp_path: Path) -> None:
    report = read(run_recording(context(tmp_path, FakeSimulator())))

    assert report["passed"] is False


def test_t02_capture_writes_the_crop_index_and_records_the_prop(tmp_path: Path) -> None:
    report = read(run_roof_capture(context(tmp_path, FakeSimulator())))
    index = read(tmp_path / "t02-capture" / "crops.json")

    assert report["passed"] is True
    assert len(index["crops"]) == 100
    assert report["measure"]["prop"] == "static.prop.travelcase"
    assert report["measure"]["pairs_with_a_visible_box"] == 50
    assert set(report["measure"]["prop_sizes_meters"]) == set(ROOF_PROPS)
    assert report["measure"]["skipped"] == ["vehicle.a: did not fit"]


def test_t03_reports_not_supported_when_no_plate_change_is_localized(tmp_path: Path) -> None:
    report = read(run_plates(context(tmp_path, FakeSimulator())))

    assert report["passed"] is False
    assert report["result"].startswith("not supported")
    assert report["measure"]["models_tried"] == ["vehicle.a", "vehicle.b"]


def test_t04_tables_each_item_per_model_and_ignores_the_whole_body_trial(tmp_path: Path) -> None:
    report = read(run_appearance(context(tmp_path, FakeSimulator())))

    assert report["measure"]["table"]["vehicle.a"] == {
        "wheels": False,
        "tint": True,
        "dirt": False,
        "stickers": False,
    }
    assert report["measure"]["models_per_item"]["tint"] == ["vehicle.a", "vehicle.b"]


def test_t05_passes_when_the_same_seed_repeats_and_a_different_seed_does_not(tmp_path: Path) -> None:
    report = read(run_repeat(context(tmp_path, FakeSimulator())))

    assert report["passed"] is True
    assert report["measure"]["same_seed"]["largest_difference_meters"] == 0.0
    assert report["measure"]["other_seed_control"]["frames_over_tolerance"] == 3
    assert report["measure"]["largest_displacement_meters"] == 2.0


def test_t06_lists_the_views_and_waits_for_the_visual_review(tmp_path: Path) -> None:
    report = read(run_factory_plates(context(tmp_path, FakeSimulator())))

    assert report["passed"] is False
    assert report["measure"]["judged"] is False
    assert report["measure"]["views"]["vehicle.a"] == ["vehicle.a-rear.png", "vehicle.a-front.png"]


def test_t02_capture_fails_when_the_box_is_not_visible_in_the_pairs(tmp_path: Path) -> None:
    simulator = FakeSimulator()
    original = simulator.capture_roof_pairs

    def hidden_box(pairs: int, folder: Path, props: Sequence[str]) -> RoofCapture:
        capture = original(pairs, folder, props)
        return replace(capture, visible_shares=[0.0] * pairs)

    simulator.capture_roof_pairs = hidden_box
    report = read(run_roof_capture(context(tmp_path, simulator)))

    assert report["passed"] is False
    assert report["measure"]["pairs_with_a_visible_box"] == 0
