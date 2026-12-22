import json
from pathlib import Path
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.cli.process_command import FAILURE_EXIT_CODE
from argos.evaluation.domain.validation.selection import DetectorResult
from argos.platform.config import REPOSITORY_ROOT

DEFAULT_OUTPUT = REPOSITORY_ROOT / "vision"
RESULTS_FOLDER = "validation-results"
CACHE_FOLDER = "validation"
SESSION_FOLDER = "carla-probe"
RESULTS_PATH = "results"
PROVISIONAL_FILE = "limits.provisional.json"
PASS_PARAMETER = "pass"
FIRST_LABEL = "first pass"
REFIT_LABEL = "refit on the chosen detector"


def validate_models(
    context: typer.Context,
    output: Annotated[
        Path, typer.Option(help="Folder that receives limits.json and validation-results")
    ] = DEFAULT_OUTPUT,
    refit_from: Annotated[
        Path | None, typer.Option(help="Summary of an earlier pass whose chosen detector is kept as it is")
    ] = None,
) -> None:
    logger = structlog.get_logger()
    data_dir = settings_of(context).data_dir
    try:
        outcome_written = run(data_dir, output, refit_from)
    except Exception as error:
        logger.error("validation_failed", error_type=type(error).__name__, detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    logger.info("validation_finished", limits=str(outcome_written))


def run(data_dir: Path, output: Path, refit_from: Path | None = None) -> Path:
    from argos.evaluation.adapters.validation_runtime import build_ports, tracker_defaults
    from argos.evaluation.adapters.validation_scenarios import SESSION, admit_scenarios, load_truth, verify_file
    from argos.evaluation.validation.outputs import LIMITS_FILE, write_outputs
    from argos.evaluation.validation.plan import load_plan
    from argos.evaluation.validation.runner import run_validation
    from argos.platform.experiments.collectors import default_collectors
    from argos.platform.experiments.tracker import ExperimentTracker
    from argos.platform.manifest.store import read_manifest

    logger = structlog.get_logger()
    plan = load_plan()
    collectors = default_collectors()
    commit = collectors.git_commit() or ""
    logger.info("validation_started", commit=commit, git_dirty=collectors.git_dirty())
    admitted = admit_scenarios(
        plan.scenarios, data_dir / SESSION_FOLDER / SESSION / RESULTS_PATH, read_manifest(), plan.scenarios
    )
    for scenario in admitted:
        verify_file(scenario.video)
    truths = [load_truth(scenario) for scenario in admitted]
    scenarios = {scenario.name: scenario for scenario in admitted}
    hashes = {scenario.name: scenario.video.sha256 for scenario in admitted}
    fixed = fixed_detector_of(refit_from) if refit_from is not None else None
    pass_label = REFIT_LABEL if fixed is not None else FIRST_LABEL
    ports = build_ports(
        data_dir,
        scenarios,
        tracker_defaults(output / PROVISIONAL_FILE),
        ExperimentTracker(data_dir),
        collectors,
        {PASS_PARAMETER: pass_label},
    )
    outcome = run_validation(truths, hashes, plan, ports, data_dir / CACHE_FOLDER, fixed)
    vehicles = sum(len(truth.vehicles) for truth in truths)
    with_cargo = sum(vehicle.cargo for truth in truths for vehicle in truth.vehicles.values())
    write_outputs(outcome, plan, output, output / RESULTS_FOLDER, commit, vehicles, with_cargo, pass_label)
    return output / LIMITS_FILE


def fixed_detector_of(summary: Path) -> DetectorResult:
    return DetectorResult(**json.loads(summary.read_text(encoding="utf-8"))["chosen_detector"])
