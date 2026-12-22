from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import structlog

from argos.evaluation.assessment.execution import Execution, Ports, SearchSettings, compare, run_execution
from argos.evaluation.assessment.frozen_inputs import FrozenLimits, check_lock, fingerprints_of
from argos.evaluation.assessment.summary import SummaryInputs, metrics_of, summary_document, write_summary
from argos.evaluation.assessment.targets import EVALUATION_SCENARIOS, target_rows
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth
from argos.matching.adapters.search_contract import CONTRACT_VERSION
from argos.platform.experiments.collectors import Collectors
from argos.platform.experiments.metadata import EvaluationFields, Parameter, RunMetadata, build_metadata
from argos.platform.experiments.tracker import ExperimentTracker

RUN_TYPE: Final = "evaluation"


@dataclass(frozen=True, slots=True)
class EvaluationRequest:
    names: tuple[str, ...]
    truths: Mapping[str, ScenarioTruth]
    limits: FrozenLimits
    evaluation_set_sha256: str
    settings: SearchSettings
    new_spec_version: bool
    public_folder: Path
    private_folder: Path
    seed: int
    expected_scenarios: int = EVALUATION_SCENARIOS


@dataclass(frozen=True, slots=True)
class EvaluationOutcome:
    summary_path: Path
    reproducible: bool
    differences: tuple[str, ...]
    targets_met: bool


def run_evaluation(
    request: EvaluationRequest,
    make_ports: Callable[[], Ports],
    collectors: Collectors,
    experiments: ExperimentTracker,
) -> EvaluationOutcome:
    logger = structlog.get_logger()
    commit = collectors.git_commit() or ""
    check_lock(request.public_folder, request.limits.sha256, commit, request.new_spec_version)
    logger.info("evaluation_started", commit=commit, git_dirty=collectors.git_dirty(), scenarios=len(request.names))
    first = _execute(request, make_ports, 1)
    second = _execute(request, make_ports, 2)
    comparison = compare(first, second)
    if not comparison.identical:
        logger.error("evaluation_not_reproducible", differences=list(comparison.differences))
    metadata = build_metadata(
        RUN_TYPE,
        request.seed,
        _parameters(request),
        collectors,
        EvaluationFields(fingerprints_of(first.models), CONTRACT_VERSION),
    )
    inputs = _summary_inputs(request, metadata, first, comparison.identical, comparison.differences)
    document = summary_document(inputs)
    with experiments.run(metadata) as run:
        run.log_metrics(metrics_of(inputs))
    path = write_summary(document, request.public_folder, request.private_folder)
    targets_met = all(row.met for row in inputs.rows)
    logger.info("evaluation_finished", summary=path.name, reproducible=comparison.identical, targets_met=targets_met)
    return EvaluationOutcome(path, comparison.identical, comparison.differences, targets_met)


def _execute(request: EvaluationRequest, make_ports: Callable[[], Ports], position: int) -> Execution:
    execution = run_execution(request.names, request.truths, make_ports(), request.settings)
    structlog.get_logger().info(
        "execution_finished",
        position=position,
        frames_per_second=round(execution.performance.frames_per_second, 2),
        peak_memory_gigabytes=round(execution.performance.peak_memory_gigabytes, 2),
        search_p95_seconds=round(execution.performance.search_p95_seconds, 4),
    )
    return execution


def _parameters(request: EvaluationRequest) -> dict[str, Parameter]:
    limits = request.limits
    return {
        "scenarios": len(request.names),
        "search_limit": request.settings.limit,
        "aggregation": request.settings.aggregation.value,
        "detector_size": limits.detector_size,
        "detector_precision": limits.detector_precision,
        "tracker": limits.tracker,
        "siglip_precision": limits.siglip_precision,
        "limits_sha256": limits.sha256,
        "evaluation_set_sha256": request.evaluation_set_sha256,
        "new_spec_version": request.new_spec_version,
    }


def _summary_inputs(
    request: EvaluationRequest,
    metadata: RunMetadata,
    first: Execution,
    identical: bool,
    differences: Sequence[str],
) -> SummaryInputs:
    return SummaryInputs(
        metadata=metadata,
        limits_sha256=request.limits.sha256,
        evaluation_set_sha256=request.evaluation_set_sha256,
        measures=first.measures,
        rows=target_rows(first.measures, first.performance, request.expected_scenarios),
        performance=first.performance,
        search_opening_seconds=first.opening_seconds,
        timed_searches=first.timing.count,
        scenarios=first.measurements,
        new_spec_version=request.new_spec_version,
        reproducibility={"identical": identical, "differences": list(differences)},
    )
