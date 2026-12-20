import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from argos.evaluation.probe.ports import Catalogue, ProbeSimulator
from argos.evaluation.probe.run import main


class FakeSimulator:
    def __init__(self, writes_frame: bool = True) -> None:
        self.writes_frame = writes_frame

    def versions(self) -> Mapping[str, str]:
        return {"carla_server": "1.0", "carla_client": "1.0"}

    def catalogue(self) -> Catalogue:
        return Catalogue("Town10HD", {"vehicle.nissan.patrol": ["color"]}, ["static.prop.travelcase"])

    def capture_frame(self, destination: Path) -> None:
        if self.writes_frame:
            destination.write_bytes(b"png")

    def objects_added_by_vehicle(self, model: str) -> Sequence[str]:
        return [f"{model}_body"]


def run(output: Path, simulator: ProbeSimulator) -> dict[str, object]:
    code = main(["--test", "smoke", "--host", "carla", "--output", str(output)], lambda host: simulator)

    assert code == 0
    return json.loads((output / "smoke" / "report.json").read_text(encoding="utf-8"))


def test_smoke_report_has_question_measure_result_and_versions(tmp_path: Path) -> None:
    report = run(tmp_path, FakeSimulator())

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
    report = run(tmp_path, FakeSimulator(writes_frame=False))

    assert report["passed"] is False


def test_an_unknown_test_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["--test", "t99", "--host", "carla", "--output", str(tmp_path)], lambda host: FakeSimulator())
