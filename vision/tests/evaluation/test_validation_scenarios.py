import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from argos.evaluation.adapters.validation_scenarios import (
    SESSION,
    AdmittedScenario,
    ScenarioRefusedError,
    admit_scenarios,
    load_truth,
    verify_file,
)
from argos.platform.manifest.model import Manifest, ManifestFile

ALLOWED = ("val01", "val02")


def document(
    name: str = "val01", usage: str = "validation", frames: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    box = {"left": 100, "top": 50, "width": 120, "height": 80}
    small = {"left": 900, "top": 50, "width": 30, "height": 20}
    default_frames = [
        {
            "frame_index": index,
            "vehicles": [
                {"identity": "vehicle-01", "box": box, "visible_share": 1.0},
                {"identity": "vehicle-02", "box": small, "visible_share": 1.0},
                {"identity": "vehicle-03", "box": box, "visible_share": 0.3},
            ],
            "unclaimed": [],
        }
        for index in range(3)
    ]
    return {
        "scenario": name,
        "usage": usage,
        "seed": 1,
        "frames_per_second": 10,
        "width": 1920,
        "height": 1080,
        "vehicles": [
            {
                "identity": f"vehicle-0{number}",
                "model": "vehicle.kia.niro",
                "vehicle_type": "car",
                "body_style": "suv",
                "large": False,
                "color": "brown",
                "cargo": number == 1,
                "cargo_prop": "none",
                "role": "other",
            }
            for number in (1, 2, 3)
        ],
        "frames": default_frames if frames is None else frames,
    }


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(
    root: Path,
    name: str = "val01",
    manifest_usage: str = "validation",
    truth: dict[str, Any] | None = None,
    session: str = SESSION,
    report: dict[str, Any] | None = None,
) -> tuple[Path, Manifest]:
    results = root / session / "results"
    folder = results / "scenarios" / name
    folder.mkdir(parents=True)
    (folder / "video.webm").write_bytes(b"not a real video")
    (folder / "ground-truth.json").write_text(json.dumps(truth or document(name)), encoding="utf-8")
    (folder / "report.json").write_text(
        json.dumps({"weather": "sunny"} if report is None else report), encoding="utf-8"
    )
    entries = tuple(
        ManifestFile(
            path=f"scenarios/{name}/{file}",
            sha256=sha256_of(folder / file),
            origin="test",
            license="CC-BY-4.0",
            recorded_at="2026-12-22T00:00:00Z",
            scenario=name,
            seed=1,
            usage=manifest_usage,  # type: ignore[arg-type]
        )
        for file in ("video.webm", "ground-truth.json", "report.json")
    )
    return results, Manifest(schema_version="1.0.0", files=entries)


def admitted(tmp_path: Path, **options: Any) -> AdmittedScenario:
    results, manifest = build(tmp_path, **options)
    return admit_scenarios(["val01"], results, manifest, ALLOWED)[0]


def test_a_validation_scenario_of_the_plan_is_admitted(tmp_path: Path) -> None:
    results, manifest = build(tmp_path)

    scenarios = admit_scenarios(["val01"], results, manifest, ALLOWED)

    assert [scenario.name for scenario in scenarios] == ["val01"]
    assert scenarios[0].video.path.name == "video.webm"


@pytest.mark.parametrize(
    "name", ["eval01", "eval20", "showcase01", "val09", "val1", "VAL01", "../eval01", "val01/../eval01", ""]
)
def test_a_name_outside_the_plan_is_refused(tmp_path: Path, name: str) -> None:
    results, manifest = build(tmp_path)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios([name], results, manifest, ALLOWED)

    assert caught.value.code == "not_in_the_plan"


def test_a_refused_scenario_is_decided_without_reading_any_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    results, manifest = build(tmp_path, name="val01")

    def forbidden(*_: object, **__: object) -> None:
        raise AssertionError("a file was touched")

    for attribute in ("open", "read_bytes", "read_text", "exists", "is_file", "iterdir"):
        monkeypatch.setattr(Path, attribute, forbidden)

    with pytest.raises(ScenarioRefusedError):
        admit_scenarios(["eval01"], results, manifest, ALLOWED)

    assert admit_scenarios(["val01"], results, manifest, ALLOWED)[0].name == "val01"


def test_one_bad_name_refuses_the_whole_list_before_admitting_any(tmp_path: Path) -> None:
    results, manifest = build(tmp_path)

    with pytest.raises(ScenarioRefusedError):
        admit_scenarios(["val01", "eval01"], results, manifest, ALLOWED)


@pytest.mark.parametrize("usage", ["evaluation", "showcase", "training"])
def test_a_manifest_that_says_another_usage_refuses_even_a_name_of_the_plan(tmp_path: Path, usage: str) -> None:
    results, manifest = build(tmp_path, manifest_usage=usage)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios(["val01"], results, manifest, ALLOWED)

    assert caught.value.code == "usage_is_not_validation"


def test_a_scenario_without_manifest_entries_is_refused(tmp_path: Path) -> None:
    results, _ = build(tmp_path)

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios(["val01"], results, Manifest.empty(), ALLOWED)

    assert caught.value.code == "not_in_the_manifest"


def test_a_folder_of_another_session_is_refused(tmp_path: Path) -> None:
    results, manifest = build(tmp_path, session="session-20261221T222441Z")

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios(["val01"], results, manifest, ALLOWED)

    assert caught.value.code == "wrong_session"


def test_the_ground_truth_of_an_admitted_scenario_is_read(tmp_path: Path) -> None:
    truth = load_truth(admitted(tmp_path))

    assert truth.name == "val01"
    assert truth.weather == "sunny"
    assert (truth.frames_per_second, truth.width, truth.height) == (10, 1920, 1080)
    assert len(truth.frames) == 3
    assert truth.vehicles["vehicle-01"].cargo is True
    assert truth.vehicles["vehicle-02"].vehicle_type == "car"


def test_only_wide_and_visible_enough_vehicles_are_counted_and_the_rest_are_ignored(tmp_path: Path) -> None:
    truth = load_truth(admitted(tmp_path))

    assert list(truth.frames[0].counted) == ["vehicle-01"]
    assert len(truth.frames[0].ignored) == 2


def test_a_file_with_another_hash_than_the_manifest_is_refused(tmp_path: Path) -> None:
    scenario = admitted(tmp_path)
    scenario.ground_truth.path.write_text(json.dumps(document()) + " ", encoding="utf-8")

    with pytest.raises(ScenarioRefusedError) as caught:
        load_truth(scenario)

    assert caught.value.code == "hash_mismatch"


def test_the_video_is_checked_against_the_manifest_hash(tmp_path: Path) -> None:
    scenario = admitted(tmp_path)

    verify_file(scenario.video)
    scenario.video.path.write_bytes(b"changed")

    with pytest.raises(ScenarioRefusedError) as caught:
        verify_file(scenario.video)

    assert caught.value.code == "hash_mismatch"


def tampered(tmp_path: Path, truth: dict[str, Any]) -> AdmittedScenario:
    return admitted(tmp_path, truth=truth)


@pytest.mark.parametrize(
    ("truth", "code"),
    [
        (document(usage="evaluation"), "ground_truth_usage"),
        (document(name="val02"), "ground_truth_scenario"),
        (document(frames=[{"frame_index": 1, "vehicles": [], "unclaimed": []}]), "frame_index"),
        (document(frames=[{"frame_index": 0, "vehicles": [], "unclaimed": [{"box": {}}]}]), "unclaimed_vehicles"),
    ],
)
def test_a_ground_truth_that_contradicts_the_scenario_is_refused(
    tmp_path: Path, truth: dict[str, Any], code: str
) -> None:
    with pytest.raises(ScenarioRefusedError) as caught:
        load_truth(tampered(tmp_path, truth))

    assert caught.value.code == code


def test_a_frame_without_vehicles_has_nothing_counted(tmp_path: Path) -> None:
    frames: list[dict[str, Any]] = [{"frame_index": index, "vehicles": [], "unclaimed": []} for index in range(2)]

    truth = load_truth(tampered(tmp_path, document(frames=frames)))

    assert all(not frame.counted and not frame.ignored for frame in truth.frames)


def test_a_ground_truth_missing_a_field_is_refused(tmp_path: Path) -> None:
    broken = document()
    del broken["width"]

    with pytest.raises(ScenarioRefusedError) as caught:
        load_truth(tampered(tmp_path, broken))

    assert caught.value.code == "ground_truth_invalid"


def test_a_report_without_weather_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ScenarioRefusedError) as caught:
        load_truth(admitted(tmp_path, report={"passed": True}))

    assert caught.value.code == "report_invalid"


def test_a_folder_that_is_a_link_to_somewhere_else_is_refused(tmp_path: Path) -> None:
    results, manifest = build(tmp_path)
    folder = results / "scenarios" / "val01"
    elsewhere = tmp_path / "elsewhere"
    folder.rename(elsewhere)
    try:
        folder.symlink_to(elsewhere, target_is_directory=True)
    except OSError:
        pytest.skip("this machine does not allow links")

    with pytest.raises(ScenarioRefusedError) as caught:
        admit_scenarios(["val01"], results, manifest, ALLOWED)

    assert caught.value.code == "not_in_the_plan"


def test_a_large_vehicle_without_body_style_or_color_is_read(tmp_path: Path) -> None:
    large = document()
    large["vehicles"][1].update({"vehicle_type": "truck", "body_style": None, "color": None, "large": True})

    truth = load_truth(tampered(tmp_path, large))

    assert truth.vehicles["vehicle-02"].body_style is None
    assert truth.vehicles["vehicle-02"].color is None
    assert truth.vehicles["vehicle-02"].large is True
