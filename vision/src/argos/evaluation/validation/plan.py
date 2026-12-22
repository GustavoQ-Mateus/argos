import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from argos.vision.domain.features import Feature
from argos.vision.domain.observation import OBSERVED_GROUPS

PLAN_FILE: Final = Path(__file__).resolve().parents[4] / "validation-plan.json"
COLOR_PLACEHOLDER: Final = "{color}"


class PlanError(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"the validation plan is not usable: {code}")


@dataclass(frozen=True, slots=True)
class PhraseCandidates:
    body_style: tuple[tuple[str, ...], ...]
    color: tuple[str, ...]
    cargo: tuple[tuple[str, ...], ...]

    def count(self, feature: Feature) -> int:
        return len(self._of(feature))

    def phrases(self, feature: Feature, candidate: int) -> tuple[str, ...]:
        chosen = self._of(feature)[candidate]
        if isinstance(chosen, str):
            return tuple(chosen.replace(COLOR_PLACEHOLDER, str(value)) for value in OBSERVED_GROUPS[feature])
        return chosen

    def _of(self, feature: Feature) -> tuple[Any, ...]:
        return {Feature.BODY_STYLE: self.body_style, Feature.COLOR: self.color, Feature.CARGO: self.cargo}[feature]


@dataclass(frozen=True, slots=True)
class ValidationPlan:
    scenarios: tuple[str, ...]
    sizes: tuple[str, ...]
    precisions: tuple[str, ...]
    trackers: tuple[str, ...]
    pipeline_threshold: float
    score_floor: float
    close_delays: tuple[float, ...]
    minimum_frames: tuple[int, ...]
    border_margins: tuple[int, ...]
    crop_widths: tuple[int, ...]
    crop_intervals: tuple[float, ...]
    confidence_grid: tuple[float, ...]
    minimum_frames_per_second: float
    maximum_memory_gigabytes: float
    phrases: PhraseCandidates


def load_plan(path: Path = PLAN_FILE) -> ValidationPlan:
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("status") != "pre-registered":
        raise PlanError("not_pre_registered")
    selection = document["selection"]
    formation = selection["formation_limits"]["grid"]
    crops = selection["crop_limits"]["grid"]
    candidates = document["phrases_candidates"]
    plan = ValidationPlan(
        scenarios=tuple(document["sample"]["scenarios"]),
        sizes=tuple(document["detection"]["sizes"]),
        precisions=tuple(document["detection"]["precisions"]),
        trackers=tuple(document["tracking"]["trackers"]),
        pipeline_threshold=float(document["detection"]["pipeline_threshold"]),
        score_floor=float(document["detection"]["average_precision_score_floor"]),
        close_delays=tuple(float(value) for value in formation["track_close_delay_seconds"]),
        minimum_frames=tuple(int(value) for value in formation["min_track_frames"]),
        border_margins=tuple(int(value) for value in crops["border_margin_pixels"]),
        crop_widths=tuple(int(value) for value in crops["min_crop_width_pixels"]),
        crop_intervals=tuple(float(value) for value in crops["min_crop_interval_seconds"]),
        confidence_grid=tuple(float(value) for value in selection["confidence_limits"]["grid"]),
        minimum_frames_per_second=float(selection["eliminatory"]["minimum_frames_per_second"]),
        maximum_memory_gigabytes=float(selection["eliminatory"]["maximum_peak_video_memory_gigabytes"]),
        phrases=PhraseCandidates(
            body_style=tuple(tuple(group) for group in candidates["body_style"]),
            color=tuple(candidates["color"]),
            cargo=tuple(tuple(group) for group in candidates["cargo"]),
        ),
    )
    _check_phrases(plan.phrases)
    return plan


def _check_phrases(phrases: PhraseCandidates) -> None:
    for feature in (Feature.BODY_STYLE, Feature.COLOR, Feature.CARGO):
        expected = len(OBSERVED_GROUPS[feature])
        for candidate in range(phrases.count(feature)):
            if len(phrases.phrases(feature, candidate)) != expected:
                raise PlanError(f"phrases_of_{feature.value}")
