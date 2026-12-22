import json
from collections.abc import Mapping
from dataclasses import asdict
from pathlib import Path
from typing import Any

from argos.evaluation.domain.validation.group_scores import GroupScore
from argos.evaluation.validation.plan import ValidationPlan
from argos.evaluation.validation.readings import BODY_STYLE, CARGO, COLOR, TYPE
from argos.evaluation.validation.runner import Outcome

LIMITS_STATUS = "validated"
PROVISIONAL_FILE = "limits.provisional.json"
LIMITS_FILE = "limits.json"
SUMMARY_FILE = "summary.json"
DETECTION_THRESHOLD_ORIGIN = "validation plan, pipeline threshold fixed before the measurements"
CONFIDENCE_FEATURES = {
    "type_confidence": TYPE,
    "body_style_confidence": BODY_STYLE,
    "color_confidence": COLOR,
    "cargo_confidence": CARGO,
}


def limits_document(
    outcome: Outcome, plan: ValidationPlan, provisional: Path, commit: str, pass_label: str
) -> dict[str, Any]:
    base = json.loads(provisional.read_text(encoding="utf-8"))
    source = f"validation set {plan.scenarios[0]} to {plan.scenarios[-1]}, code commit {commit[:12]}, {pass_label}"
    return {
        "status": LIMITS_STATUS,
        "note": "Chosen on the validation scenarios only, with the rules of validation-plan.json.",
        "models": _models(outcome, plan),
        "detector": {"detection_threshold": {"value": plan.pipeline_threshold, "origin": DETECTION_THRESHOLD_ORIGIN}},
        "tracker": base["tracker"],
        "limits": _limits(outcome, source),
    }


def _models(outcome: Outcome, plan: ValidationPlan) -> dict[str, Any]:
    return {
        "detector_size": outcome.detector.size,
        "detector_precision": outcome.detector.precision,
        "tracker": outcome.tracker.name,
        "siglip_precision": outcome.siglip_precision,
        "phrase_candidates": {feature.value: choice for feature, choice in outcome.phrase_choices.items()},
        "phrases": phrase_text(plan, outcome),
    }


def _limits(outcome: Outcome, source: str) -> dict[str, Any]:
    limits = outcome.limits
    formation = outcome.formation
    crop = outcome.crop
    formation_origin = (
        f"{source}, formation stage: bad passage rate {formation.bad_rate:.4f} "
        f"over {formation.with_identity} passages with a main identity"
    )
    crop_origin = f"{source}, crop stage: correct readings share {crop.hit_share:.4f}"
    document: dict[str, Any] = {
        "track_close_delay_seconds": {"value": limits.track_close_delay_seconds, "origin": formation_origin},
        "min_track_frames": {"value": limits.min_track_frames, "origin": formation_origin},
        "border_margin_pixels": {"value": limits.border_margin_pixels, "origin": crop_origin},
        "min_crop_width_pixels": {"value": limits.min_crop_width_pixels, "origin": crop_origin},
        "min_crop_interval_seconds": {"value": limits.min_crop_interval_seconds, "origin": crop_origin},
    }
    for name, feature in CONFIDENCE_FEATURES.items():
        choice = outcome.confidence_choices[feature]
        reached = "target reached" if choice.target_reached else "target not reached in validation"
        document[name] = {
            "value": getattr(limits, name),
            "origin": f"{source}, confidence stage: {reached}",
        }
    return document


def summary_document(
    outcome: Outcome, plan: ValidationPlan, commit: str, vehicles: int, with_cargo: int, pass_label: str
) -> dict[str, Any]:
    return {
        "commit": commit,
        "pass": pass_label,
        "sample": {"scenarios": len(plan.scenarios), "vehicles": vehicles, "vehicles_with_cargo": with_cargo},
        "detectors": [asdict(result) for result in outcome.detectors],
        "chosen_detector": asdict(outcome.detector),
        "detector_reverted_to_full_precision": outcome.detector_reverted_to_reference,
        "trackers": [asdict(result) for result in outcome.trackers],
        "chosen_tracker": outcome.tracker.name,
        "formations": [asdict(result) for result in outcome.formations],
        "chosen_formation": asdict(outcome.formation),
        "crops": [asdict(result) for result in outcome.crops],
        "chosen_crops": asdict(outcome.crop),
        "phrases": {
            feature.value: {"accuracies": list(values), "chosen": outcome.phrase_choices[feature]}
            for feature, values in outcome.phrase_accuracies.items()
        },
        "siglip_precision": {"accuracies": outcome.siglip_precisions, "chosen": outcome.siglip_precision},
        "confidence": {
            name: {
                "curve": [asdict(point) for point in curve],
                "chosen": asdict(outcome.confidence_choices[name]),
            }
            for name, curve in outcome.confidence_curves.items()
        },
        "final": {
            "runs": [asdict(run) for run in outcome.final.runs],
            "passages_in_selection": outcome.final.passages_in_selection,
        },
        "limits": asdict(outcome.limits),
        "by_group": _groups(outcome.breakdown),
        "by_group_without_confidence": _groups(outcome.breakdown_without_confidence),
        "by_truth": {
            feature: {truth: list(counts) for truth, counts in values.items()}
            for feature, values in outcome.by_truth.items()
        },
        "note": "Aggregates over the validation scenarios only. Small sample, a guide and not a guarantee.",
    }


def write_outputs(
    outcome: Outcome,
    plan: ValidationPlan,
    folder: Path,
    results_dir: Path,
    commit: str,
    vehicles: int,
    with_cargo: int,
    pass_label: str,
) -> None:
    limits = limits_document(outcome, plan, folder / PROVISIONAL_FILE, commit, pass_label)
    _write(folder / LIMITS_FILE, limits)
    _write(results_dir / SUMMARY_FILE, summary_document(outcome, plan, commit, vehicles, with_cargo, pass_label))


def _groups(scores: Mapping[str, Mapping[str, GroupScore]]) -> dict[str, dict[str, Any]]:
    return {feature: {group: asdict(score) for group, score in groups.items()} for feature, groups in scores.items()}


def _write(path: Path, document: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def phrase_text(plan: ValidationPlan, outcome: Outcome) -> dict[str, list[str]]:
    return {
        feature.value: list(plan.phrases.phrases(feature, choice)) for feature, choice in outcome.phrase_choices.items()
    }
