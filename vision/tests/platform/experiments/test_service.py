from pathlib import Path

import pytest
from mlflow import MlflowClient

from argos.platform.experiments.metadata import MissingRequiredFieldsError
from argos.platform.experiments.service import execute_smoke
from argos.platform.experiments.tracker import ExperimentTracker, tracking_uri

from .support import complete_collectors


@pytest.mark.integration
def test_smoke_records_the_run_and_the_same_seed_gives_the_same_metrics(tmp_path: Path) -> None:
    tracker = ExperimentTracker(tmp_path)

    first = execute_smoke(7, tracker, complete_collectors())
    second = execute_smoke(7, tracker, complete_collectors())
    third = execute_smoke(8, tracker, complete_collectors())

    client = MlflowClient(tracking_uri=tracking_uri(tmp_path), registry_uri=tracking_uri(tmp_path))

    def metrics(run_id: str) -> dict[str, float]:
        recorded = client.get_run(run_id).data.metrics
        return {name: value for name, value in recorded.items() if name != "duration_seconds"}

    assert metrics(first) == metrics(second)
    assert metrics(first) != metrics(third)


def test_refused_run_creates_nothing(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"

    with pytest.raises(MissingRequiredFieldsError):
        execute_smoke(7, ExperimentTracker(data_dir), complete_collectors(git_commit=lambda: None))

    assert not data_dir.exists()
