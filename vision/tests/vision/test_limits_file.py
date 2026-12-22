import json
from pathlib import Path

import pytest

from argos.platform.config import REPOSITORY_ROOT
from argos.vision.adapters.limits_file import LimitsError, resolve_limits

PROVISIONAL = REPOSITORY_ROOT / "vision" / "limits.provisional.json"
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


def test_the_provisional_file_has_a_library_default_with_its_origin_and_leaves_the_rest_empty() -> None:
    document = json.loads(PROVISIONAL.read_text(encoding="utf-8"))

    assert document["status"] == "provisional"
    assert document["detector"]["detection_threshold"]["value"] == 0.5
    assert "default" in document["detector"]["detection_threshold"]["origin"]
    assert all(entry["value"] is None for entry in document["limits"].values())
    for tracker in document["tracker"].values():
        assert all("default" in entry["origin"] for entry in tracker.values())


def test_limits_without_a_value_are_listed_and_refused() -> None:
    with pytest.raises(LimitsError, match="min_track_frames") as error:
        resolve_limits(PROVISIONAL, "ocsort", [])

    assert "cargo_confidence" in str(error.value)


def test_every_empty_limit_passed_on_the_command_line_gives_the_limits_and_the_library_defaults() -> None:
    resolved = resolve_limits(PROVISIONAL, "ocsort", CHOICES)

    assert resolved.limits.min_track_frames == 4
    assert resolved.limits.cargo_confidence == 0.55
    assert resolved.detection_threshold == 0.5
    assert resolved.tracker_parameters["lost_track_buffer"] == 30
    assert resolved.provisional
    assert resolved.origins["cargo_confidence"] == "command line option"
    assert "default" in resolved.origins["tracker.lost_track_buffer"]


def test_a_tracker_setting_can_be_changed_with_its_prefix() -> None:
    resolved = resolve_limits(PROVISIONAL, "bytetrack", [*CHOICES, "tracker.lost_track_buffer=45"])

    assert resolved.tracker_parameters["lost_track_buffer"] == 45
    assert "track_activation_threshold" in resolved.tracker_parameters


def test_an_unknown_limit_is_refused() -> None:
    with pytest.raises(LimitsError, match="unknown limit: speed"):
        resolve_limits(PROVISIONAL, "ocsort", [*CHOICES, "speed=3"])


@pytest.mark.parametrize("text", ["noequals", "=3", "min_track_frames=many"])
def test_an_option_that_is_not_name_equals_number_is_refused(text: str) -> None:
    with pytest.raises(LimitsError):
        resolve_limits(PROVISIONAL, "ocsort", [text])


def test_an_unknown_tracker_is_refused() -> None:
    with pytest.raises(LimitsError, match="no settings for the tracker"):
        resolve_limits(PROVISIONAL, "sort", CHOICES)


def test_a_file_that_is_not_json_is_refused(tmp_path: Path) -> None:
    broken = tmp_path / "limits.json"
    broken.write_text("{", encoding="utf-8")

    with pytest.raises(LimitsError, match="JSON"):
        resolve_limits(broken, "ocsort", [])


def test_a_value_that_is_not_a_number_in_the_file_is_refused(tmp_path: Path) -> None:
    broken = tmp_path / "limits.json"
    broken.write_text(
        json.dumps({"tracker": {"ocsort": {}}, "limits": {"min_track_frames": {"value": "3", "origin": "x"}}}),
        encoding="utf-8",
    )

    with pytest.raises(LimitsError, match="number"):
        resolve_limits(broken, "ocsort", [])


def test_the_process_command_reads_the_validated_limits_by_default() -> None:
    from argos.cli.process_command import DEFAULT_LIMITS_FILE

    resolved = resolve_limits(DEFAULT_LIMITS_FILE, "bytetrack", [])

    assert DEFAULT_LIMITS_FILE.name == "limits.json"
    assert resolved.provisional is False
    assert resolved.detection_threshold == 0.5
    assert all(
        "validation set" in origin
        for name, origin in resolved.origins.items()
        if "." not in name and name != "detection_threshold"
    )


def test_the_validated_file_keeps_the_tracker_defaults_of_the_provisional_file() -> None:
    validated = resolve_limits(REPOSITORY_ROOT / "vision" / "limits.json", "ocsort", [])
    provisional = json.loads(PROVISIONAL.read_text(encoding="utf-8"))["tracker"]["ocsort"]

    assert validated.tracker_parameters == {name: entry["value"] for name, entry in provisional.items()}


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ("min_track_frames=0", "at least 1"),
        ("cargo_confidence=2", "between 0 and 1"),
        ("border_margin_pixels=-1", "negative"),
        ("min_track_frames=nan", "NaN"),
        ("border_margin_pixels=inf", "infinity"),
    ],
)
def test_a_limit_outside_its_range_is_refused_with_the_reason(override: str, reason: str) -> None:
    with pytest.raises(LimitsError, match=reason):
        resolve_limits(PROVISIONAL, "ocsort", [*CHOICES, override])
