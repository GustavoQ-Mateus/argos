import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from argos.evaluation.assessment.measures import Measures, ScenarioMeasurement
from argos.evaluation.assessment.phrases import target_of
from argos.evaluation.assessment.targets import Performance, TargetRow, search_beats_references
from argos.platform.experiments.metadata import RunMetadata

SCHEMA_VERSION: Final = "1.0.0"
SPEC: Final = "0.2.0"
MVP_FRAMES_PER_SECOND: Final = 80
COMMIT_CHARACTERS: Final = 12
NOT_PUBLISHABLE_SUFFIX: Final = "-not-publishable"
REFERENCE_METHODS: Final = ("features_only", "text_only")


@dataclass(frozen=True, slots=True)
class SummaryInputs:
    metadata: RunMetadata
    limits_sha256: str
    evaluation_set_sha256: str
    measures: Measures
    rows: tuple[TargetRow, ...]
    performance: Performance | None
    search_opening_seconds: float | None
    timed_searches: int | None
    scenarios: Sequence[ScenarioMeasurement]
    new_spec_version: bool = False
    reproducibility: Mapping[str, Any] | None = None


def summary_document(inputs: SummaryInputs) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "spec": SPEC,
        "run": _run(inputs.metadata),
        "inputs": _inputs(inputs),
        "sample": _sample(inputs.measures),
        "targets": [_row(row) for row in inputs.rows],
        "search_vs_references": _search(inputs.measures),
        "tracking": {
            "hota": inputs.measures.hota,
            "identity_switches": inputs.measures.identity_switches,
            "fragmentations": inputs.measures.fragmentations,
        },
        "characteristics": _rates(inputs.measures.features),
        "characteristics_by_group": {group: _rates(rates) for group, rates in inputs.measures.groups.items()},
        "vans_read_as": dict(inputs.measures.vans),
        "performance": _performance(inputs),
        "scenarios": [_scenario(item) for item in inputs.scenarios],
        "reproducibility": None if inputs.reproducibility is None else dict(inputs.reproducibility),
        "note": "Twenty simulated scenarios. A small sample, a guide and not a guarantee.",
    }


def write_summary(document: Mapping[str, Any], public_folder: Path, private_folder: Path) -> Path:
    run = document["run"]
    name = f"evaluation-{run['git_commit'][:COMMIT_CHARACTERS]}"
    if run["publishable"]:
        path = public_folder / f"{name}.json"
    else:
        path = private_folder / f"{name}{NOT_PUBLISHABLE_SUFFIX}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _run(metadata: RunMetadata) -> dict[str, Any]:
    return {
        "run_type": metadata.run_type,
        "seed": metadata.seed,
        "git_commit": metadata.git_commit,
        "git_dirty": metadata.git_dirty,
        "publishable": metadata.publishable,
        "python_version": metadata.python_version,
        "libraries": dict(metadata.libraries),
        "gpu": metadata.gpu,
        "gpu_driver": metadata.gpu_driver,
        "data_manifest_sha256": metadata.data_manifest_sha256,
    }


def _inputs(inputs: SummaryInputs) -> dict[str, Any]:
    fields = inputs.metadata.evaluation
    return {
        "contract_version": fields.contract_version if fields is not None else None,
        "models": [
            {"name": model.name, "version": model.version, "sha256": model.sha256}
            for model in (fields.models if fields is not None else ())
        ],
        "limits_sha256": inputs.limits_sha256,
        "evaluation_set_sha256": inputs.evaluation_set_sha256,
        "new_spec_version": inputs.new_spec_version,
    }


def _sample(measures: Measures) -> dict[str, Any]:
    return {
        "scenarios": measures.scenarios,
        "counted_vehicles": measures.counted_vehicles,
        "small_boxes_ignored": measures.small_boxes,
        "passages_with_identity": measures.passages_with_identity,
        "passages_without_identity": measures.passages_without_identity,
        "bad_passage_rate": measures.bad_passage_rate,
    }


def _row(row: TargetRow) -> dict[str, Any]:
    return {
        "name": row.name,
        "language": row.language,
        "target": row.target,
        "direction": "at_least" if row.at_least else "at_most",
        "measured": row.measured,
        "met": row.met,
    }


def _search(measures: Measures) -> dict[str, Any]:
    beats = search_beats_references(measures)
    return {
        language: {
            **{
                method: {"first": counts.first, "top_five": counts.top_five, "scenarios": counts.scenarios}
                for method, counts in methods.items()
            },
            "search_beats_both": beats[language],
        }
        for language, methods in measures.search.items()
    }


def _rates(rates: Mapping[str, Any]) -> dict[str, Any]:
    return {
        name: {
            "accuracy": value.accuracy,
            "not_observed_rate": value.not_observed_rate,
            "observed": value.observed,
            "total": value.total,
        }
        for name, value in rates.items()
    }


def _performance(inputs: SummaryInputs) -> dict[str, Any] | None:
    performance = inputs.performance
    if performance is None:
        return None
    return {
        "frames_per_second": performance.frames_per_second,
        "mvp_frames_per_second": MVP_FRAMES_PER_SECOND,
        "share_of_the_mvp_speed": performance.frames_per_second / MVP_FRAMES_PER_SECOND,
        "peak_memory_gigabytes": performance.peak_memory_gigabytes,
        "search_p95_seconds": performance.search_p95_seconds,
        "search_opening_seconds": inputs.search_opening_seconds,
        "timed_searches": inputs.timed_searches,
    }


def _scenario(item: ScenarioMeasurement) -> dict[str, Any]:
    return {
        "name": item.truth.name,
        "weather": item.truth.weather,
        "target": target_of(item.truth).identity,
        "ranks": {
            language: {"search": ranks.search, "features_only": ranks.features_only, "text_only": ranks.text_only}
            for language, ranks in item.ranks.items()
        },
    }


def metrics_of(inputs: SummaryInputs) -> dict[str, float]:
    metrics: dict[str, float] = {}
    for row in inputs.rows:
        if row.measured is not None:
            metrics[row.name if row.language is None else f"{row.name}.{row.language}"] = row.measured
    for name, rates in inputs.measures.features.items():
        metrics[f"{name}.accuracy"] = rates.accuracy
        metrics[f"{name}.not_observed_rate"] = rates.not_observed_rate
    for language, methods in inputs.measures.search.items():
        for method in REFERENCE_METHODS:
            metrics[f"search_first.{language}.{method}"] = methods[method].first
    return metrics
