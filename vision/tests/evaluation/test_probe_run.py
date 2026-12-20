import json
from pathlib import Path
from typing import Any

import pytest
from tests.evaluation.support import FakeSimulator, FakeVideo

from argos.evaluation.probe.ports import ProbeSimulator
from argos.evaluation.probe.run import main


def run(output: Path, simulator: ProbeSimulator, test: str = "smoke") -> tuple[int, dict[str, Any]]:
    code = main(
        ["--test", test, "--host", "carla", "--output", str(output)], lambda host: simulator, lambda path: FakeVideo()
    )
    return code, json.loads((output / test / "report.json").read_text(encoding="utf-8"))


def test_smoke_report_has_question_measure_result_and_versions(tmp_path: Path) -> None:
    code, report = run(tmp_path, FakeSimulator())

    assert code == 0
    assert report["test"] == "smoke"
    assert report["passed"] is True
    assert report["versions"] == {"carla_server": "1.0", "carla_client": "1.0"}
    assert report["measure"] == {
        "catalogue": {
            "map_name": "Town10HD",
            "vehicles": {"vehicle.nissan.patrol": ["color"]},
            "box_props": ["static.prop.travelcase"],
        },
        "inspected_model": "vehicle.nissan.patrol",
        "objects_added_by_vehicle": ["vehicle.nissan.patrol_body"],
    }


def test_smoke_fails_when_no_frame_is_written(tmp_path: Path) -> None:
    _, report = run(tmp_path, FakeSimulator(writes_frame=False))

    assert report["passed"] is False


def test_a_probe_that_raises_still_writes_a_report_with_the_error(tmp_path: Path) -> None:
    code, report = run(tmp_path, FakeSimulator(fails=True))

    assert code == 1
    assert report["passed"] is False
    assert report["result"] == "error"
    assert report["measure"] == {"error_type": "RuntimeError", "error": "the server went away"}


def test_an_unknown_test_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["--test", "nope", "--host", "carla", "--output", str(tmp_path)], lambda host: FakeSimulator())
