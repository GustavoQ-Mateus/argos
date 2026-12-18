from argos.platform.experiments.collectors import Collectors
from argos.platform.experiments.metadata import build_metadata
from argos.platform.experiments.smoke import SMOKE_SAMPLES, run_smoke
from argos.platform.experiments.tracker import ExperimentTracker

SMOKE_RUN_TYPE = "smoke"


def execute_smoke(seed: int | None, tracker: ExperimentTracker, collectors: Collectors) -> str:
    metadata = build_metadata(SMOKE_RUN_TYPE, seed, {"samples": SMOKE_SAMPLES}, collectors)
    with tracker.run(metadata) as run:
        run.log_metrics(run_smoke(metadata.seed))
    return run.run_id
