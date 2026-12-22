from pathlib import Path

import pytest
from typer.testing import CliRunner

from argos.cli.main import app
from argos.platform.config import REPOSITORY_ROOT

runner = CliRunner()
PROVISIONAL = REPOSITORY_ROOT / "vision" / "limits.provisional.json"
BASE = [
    "process",
    "video.webm",
    "--camera",
    "cam",
    "--detector",
    "medium",
    "--tracker",
    "ocsort",
    "--precision",
    "fp16",
]
CHOICES = [
    "track_close_delay_seconds=1.5",
    "min_track_frames=4",
    "border_margin_pixels=3",
    "min_crop_width_pixels=40",
    "min_crop_interval_seconds=0.5",
    "type_confidence=0.4",
    "body_style_confidence=0.3",
    "color_confidence=0.3",
    "cargo_confidence=0.55",
]


def with_choices(*arguments: str) -> list[str]:
    return [*BASE, *arguments, *(item for choice in CHOICES for item in ("--set", choice))]


def test_a_limit_without_a_value_stops_the_command_and_names_the_limits(project: Path) -> None:
    result = runner.invoke(app, [*BASE, "--limits-file", str(PROVISIONAL)])

    assert result.exit_code == 1
    assert "min_track_frames" in result.stderr + result.stdout
    assert not (project / "data" / "index").exists()


@pytest.mark.parametrize(
    ("option", "value"),
    [("--detector", "xlarge"), ("--tracker", "sort"), ("--precision", "int8"), ("--siglip-precision", "bf16")],
)
def test_an_option_outside_its_choices_is_refused_before_anything_loads(project: Path, option: str, value: str) -> None:
    arguments = [*with_choices(), option, value]

    result = runner.invoke(app, arguments)

    assert result.exit_code == 2
    assert not (project / "data" / "index").exists()


@pytest.mark.parametrize("camera", ["../outside", "a/b", ".hidden", ""])
def test_a_camera_that_could_leave_the_index_folder_is_refused(project: Path, camera: str) -> None:
    arguments = [*with_choices(), "--camera", camera]

    result = runner.invoke(app, arguments)

    assert result.exit_code == 2
    assert not list(project.rglob("*.sqlite"))


def test_a_tracker_setting_that_does_not_exist_is_refused(project: Path) -> None:
    result = runner.invoke(app, [*with_choices(), "--set", "tracker.speed=3"])

    assert result.exit_code == 1
    assert "unknown limit" in result.stderr + result.stdout


def test_an_invalid_limit_stops_the_command_with_a_message(project: Path) -> None:
    result = runner.invoke(app, [*with_choices(), "--set", "min_track_frames=0"])

    assert result.exit_code == 1
    assert "process_failed" in result.stderr
    assert "min_track_frames must be at least 1" in result.stderr
    assert not (project / "data" / "index").exists()


def test_without_the_pinned_programs_the_command_fails_clearly_and_leaves_no_index(project: Path) -> None:
    pytest.importorskip("rfdetr")

    result = runner.invoke(app, with_choices())

    assert result.exit_code == 1
    assert not list(project.rglob("*.sqlite"))
