import hashlib
from pathlib import Path
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.cli.notice import show_product_notice
from argos.cli.process_command import FAILURE_EXIT_CODE
from argos.evaluation.assessment.targets import EVALUATION_SCENARIOS
from argos.platform.config import REPOSITORY_ROOT
from argos.platform.manifest.store import DEFAULT_MANIFEST_PATH

VISION_FOLDER = REPOSITORY_ROOT / "vision"
DEFAULT_LIMITS_FILE = VISION_FOLDER / "limits.json"
EVALUATION_SET_FILE = VISION_FOLDER / "evaluation-set.json"
DEFAULT_OUTPUT = VISION_FOLDER / "evaluation-results"
PRIVATE_FOLDER = "evaluation"
SESSION_FOLDER = "carla-probe"
RESULTS_PATH = "results"
RUN_SEED = 0
SEARCH_LIMIT = 5
SEARCH_AGGREGATION = "max"


def evaluate(
    context: typer.Context,
    limits_file: Annotated[Path, typer.Option(help="The validated limits file the evaluation is frozen on")] = (
        DEFAULT_LIMITS_FILE
    ),
    output: Annotated[Path, typer.Option(help="Folder that receives the public summary")] = DEFAULT_OUTPUT,
    new_spec_version: Annotated[
        bool, typer.Option(help="Run again after a published evaluation, because the spec has a new version")
    ] = False,
) -> None:
    show_product_notice()
    logger = structlog.get_logger()
    data_dir = settings_of(context).data_dir
    try:
        outcome_reproducible = run(data_dir, limits_file, output, new_spec_version)
    except Exception as error:
        logger.error(
            "evaluation_failed",
            error_type=type(error).__name__,
            code=getattr(error, "code", None),
            detail=str(error),
        )
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    if not outcome_reproducible:
        raise typer.Exit(FAILURE_EXIT_CODE)


def run(
    data_dir: Path,
    limits_file: Path,
    output: Path,
    new_spec_version: bool,
    evaluation_set_file: Path = EVALUATION_SET_FILE,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    expected_scenarios: int = EVALUATION_SCENARIOS,
) -> bool:
    from argos.evaluation.adapters.evaluation_runtime import build_ports, make_deterministic
    from argos.evaluation.adapters.evaluation_set import admit_evaluation, load_evaluation_set
    from argos.evaluation.adapters.validation_scenarios import SESSION, load_truth
    from argos.evaluation.assessment.evaluate import EvaluationRequest, run_evaluation
    from argos.evaluation.assessment.execution import SearchSettings
    from argos.evaluation.assessment.frozen_inputs import load_frozen_limits
    from argos.evaluation.validation.plan import load_plan
    from argos.matching.domain.search import Aggregation
    from argos.platform.experiments.collectors import default_collectors
    from argos.platform.experiments.tracker import ExperimentTracker
    from argos.platform.manifest.store import read_manifest

    limits = load_frozen_limits(limits_file)
    evaluation_set = load_evaluation_set(evaluation_set_file)
    admitted = admit_evaluation(
        evaluation_set, data_dir / SESSION_FOLDER / SESSION / RESULTS_PATH, read_manifest(manifest_path)
    )
    scenarios = {scenario.name: scenario for scenario in admitted}
    request = EvaluationRequest(
        names=evaluation_set.names,
        truths={name: load_truth(scenario) for name, scenario in scenarios.items()},
        limits=limits,
        evaluation_set_sha256=hashlib.sha256(evaluation_set_file.read_bytes()).hexdigest(),
        settings=SearchSettings(Aggregation(SEARCH_AGGREGATION), SEARCH_LIMIT, limits.resolved.detection_threshold),
        new_spec_version=new_spec_version,
        public_folder=output,
        private_folder=data_dir / PRIVATE_FOLDER,
        seed=RUN_SEED,
        expected_scenarios=expected_scenarios,
    )
    make_deterministic(RUN_SEED)
    score_floor = load_plan().score_floor
    outcome = run_evaluation(
        request,
        lambda: build_ports(data_dir, scenarios, limits, score_floor),
        default_collectors(),
        ExperimentTracker(data_dir),
    )
    return outcome.reproducible
