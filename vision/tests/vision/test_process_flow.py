import json
import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from typer.testing import CliRunner

from argos.platform.config import REPOSITORY_ROOT

pytest.importorskip("rfdetr")

from argos.cli.main import app
from argos.vision.adapters.sqlite_index import SqliteIndex
from argos.vision.domain.features import Feature, NotObservedReason

DATA = REPOSITORY_ROOT / "data"
DEBUG_VIDEO = DATA / "carla-probe" / "session-20261221T222441Z" / "results" / "scenarios" / "val01" / "video.webm"
INDEX_ID = "test-process-flow"
CHOICES = [
    "track_close_delay_seconds=1.0",
    "min_track_frames=5",
    "border_margin_pixels=4",
    "min_crop_width_pixels=40",
    "min_crop_interval_seconds=0.5",
    "type_confidence=0.3",
    "body_style_confidence=0.3",
    "color_confidence=0.3",
    "cargo_confidence=0.5",
]
runner = CliRunner()


@pytest.fixture
def isolated_video(tmp_path: Path) -> Path:
    if not DEBUG_VIDEO.is_file():
        pytest.skip("the debugging video is not on this machine")
    video = tmp_path / "debug.webm"
    shutil.copyfile(DEBUG_VIDEO, video)
    return video


@pytest.fixture
def cleaned_index() -> Iterator[Path]:
    index = DATA / "index" / f"{INDEX_ID}.sqlite"
    paths = (index, index.with_name(f"{INDEX_ID}.debug.json"))
    for path in paths:
        path.unlink(missing_ok=True)
    yield index
    for path in paths:
        path.unlink(missing_ok=True)


@pytest.mark.integration
def test_a_whole_video_goes_through_the_pipeline_into_the_index_with_no_ground_truth_beside_it(
    isolated_video: Path, cleaned_index: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ARGOS_DATA_DIR", str(DATA))
    arguments = ["process", str(isolated_video), "--camera", "cam", "--detector", "nano", "--tracker", "ocsort"]
    arguments += ["--precision", "fp16", "--index-id", INDEX_ID]
    arguments += [item for choice in CHOICES for item in ("--set", choice)]

    result = runner.invoke(app, arguments)

    assert result.exit_code == 0, result.stderr + result.stdout
    assert not list(isolated_video.parent.glob("ground-truth*"))
    [indexed] = SqliteIndex(cleaned_index).load()
    assert indexed.video.camera_id == "cam"
    assert indexed.passages
    for entry in indexed.passages:
        assert len(entry.passage.features) == len(Feature)
        assert all(feature.regions == () for feature in entry.passage.features)
        assert entry.passage.start_seconds <= entry.passage.end_seconds
        reasons = {feature.not_observed_reason for feature in entry.passage.features if not feature.is_observed}
        assert reasons <= set(NotObservedReason)
    report = json.loads(cleaned_index.with_name(f"{INDEX_ID}.debug.json").read_text(encoding="utf-8"))
    assert report["provisional"] is True
    assert report["frames"] == 600
    assert set(report["seconds_by_stage"]) == {"read", "detect", "track", "crops", "observe"}
    assert report["peak_video_memory_bytes"] > 0
    assert "plate" not in json.dumps(report).lower()
