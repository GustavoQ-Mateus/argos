import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any, cast

from argos.vision.domain.limits import Limits

DETECTION_THRESHOLD = "detection_threshold"
TRACKER_PREFIX = "tracker."


class LimitsError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Setting:
    value: float | None
    origin: str


@dataclass(frozen=True, slots=True)
class ResolvedLimits:
    limits: Limits
    detection_threshold: float
    tracker_parameters: Mapping[str, float]
    provisional: bool
    origins: Mapping[str, str]


def read_settings(group: object, where: str) -> dict[str, Setting]:
    if not isinstance(group, dict):
        raise LimitsError(f"{where} must be an object")
    settings: dict[str, Setting] = {}
    for name, entry in cast(dict[str, Any], group).items():
        if not isinstance(entry, dict) or "value" not in entry or "origin" not in entry:
            raise LimitsError(f"{where}.{name} needs a value and an origin")
        item = cast(dict[str, Any], entry)
        value = item["value"]
        if value is not None and (isinstance(value, bool) or not isinstance(value, int | float)):
            raise LimitsError(f"{where}.{name} must be a number or null")
        settings[name] = Setting(None if value is None else float(value), str(item["origin"]))
    return settings


def parse_overrides(overrides: Sequence[str]) -> dict[str, float]:
    parsed: dict[str, float] = {}
    for text in overrides:
        name, separator, value = text.partition("=")
        if not separator or not name:
            raise LimitsError(f"{text!r} is not in the form name=value")
        try:
            parsed[name] = float(value)
        except ValueError as error:
            raise LimitsError(f"the value of {name} is not a number") from error
    return parsed


def resolve_limits(path: Path, tracker: str, overrides: Sequence[str]) -> ResolvedLimits:
    sections = read_document(path)
    trackers = sections.get("tracker", {})
    if tracker not in trackers:
        raise LimitsError(f"{path.name} has no settings for the tracker {tracker}")
    detector = read_settings(sections.get("detector", {}), "detector")
    limits = read_settings(sections.get("limits", {}), "limits")
    parameters = read_settings(trackers[tracker], f"tracker.{tracker}")
    values = {name: setting.value for name, setting in {**detector, **limits}.items()}
    tracker_values = {name: setting.value for name, setting in parameters.items()}
    origins = {name: setting.origin for name, setting in {**detector, **limits}.items()}
    origins.update({f"{TRACKER_PREFIX}{name}": setting.origin for name, setting in parameters.items()})
    for name, value in parse_overrides(overrides).items():
        target = tracker_values if name.startswith(TRACKER_PREFIX) else values
        key = name.removeprefix(TRACKER_PREFIX)
        if key not in target:
            raise LimitsError(f"unknown limit: {name}")
        target[key] = value
        origins[name] = "command line option"
    return build(values, tracker_values, sections.get("status") == "provisional", origins)


def read_document(path: Path) -> dict[str, Any]:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LimitsError(f"{path.name} could not be read as JSON") from error
    if not isinstance(document, dict):
        raise LimitsError(f"{path.name} must hold an object")
    return cast(dict[str, Any], document)


def build(
    values: Mapping[str, float | None],
    tracker_values: Mapping[str, float | None],
    provisional: bool,
    origins: Mapping[str, str],
) -> ResolvedLimits:
    missing = [name for name in [DETECTION_THRESHOLD, *(f.name for f in fields(Limits))] if values.get(name) is None]
    if missing:
        raise LimitsError(f"these limits have no value, pass --set name=value: {', '.join(missing)}")
    unset = [name for name, value in tracker_values.items() if value is None]
    if unset:
        raise LimitsError(
            f"these tracker settings have no value, pass --set {TRACKER_PREFIX}name=value: {', '.join(unset)}"
        )
    chosen = {name: value for name, value in values.items() if value is not None}
    try:
        limits = limits_of(chosen)
    except (ValueError, OverflowError) as error:
        raise LimitsError(str(error)) from error
    parameters = {name: value for name, value in tracker_values.items() if value is not None}
    return ResolvedLimits(limits, chosen[DETECTION_THRESHOLD], parameters, provisional, origins)


def limits_of(chosen: Mapping[str, float]) -> Limits:
    return Limits(
        track_close_delay_seconds=chosen["track_close_delay_seconds"],
        min_track_frames=int(chosen["min_track_frames"]),
        border_margin_pixels=int(chosen["border_margin_pixels"]),
        min_crop_width_pixels=int(chosen["min_crop_width_pixels"]),
        min_crop_interval_seconds=chosen["min_crop_interval_seconds"],
        type_confidence=chosen["type_confidence"],
        body_style_confidence=chosen["body_style_confidence"],
        color_confidence=chosen["color_confidence"],
        cargo_confidence=chosen["cargo_confidence"],
    )
