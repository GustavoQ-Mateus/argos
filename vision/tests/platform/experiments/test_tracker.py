import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from argos.platform.experiments.metadata import EvaluationFields, ModelFingerprint, build_metadata
from argos.platform.experiments.tracker import ExperimentDeletedError, ExperimentTracker, tracking_uri

from .support import COMMIT, MANIFEST_HASH, complete_collectors

pytestmark = pytest.mark.integration


def metadata(dirty: bool = False):
    return build_metadata("smoke", 7, {"samples": 10}, complete_collectors(git_dirty=lambda: dirty))


def client_for(data_dir: Path) -> MlflowClient:
    return MlflowClient(tracking_uri=tracking_uri(data_dir), registry_uri=tracking_uri(data_dir))


def only_run(data_dir: Path):
    client = client_for(data_dir)
    experiment = client.get_experiment_by_name("argos")
    assert experiment is not None
    [run] = client.search_runs([experiment.experiment_id])
    return run


def test_run_records_every_required_field_in_mlflow(tmp_path: Path) -> None:
    tracker = ExperimentTracker(tmp_path)

    with tracker.run(metadata()) as run:
        run.log_metrics({"smoke_mean": 0.5})

    recorded = only_run(tmp_path)
    assert recorded.info.status == "FINISHED"
    assert recorded.data.params == {"seed": "7", "samples": "10"}
    assert recorded.data.tags["argos.run_type"] == "smoke"
    assert recorded.data.tags["argos.git_commit"] == COMMIT
    assert recorded.data.tags["argos.git_dirty"] == "false"
    assert recorded.data.tags["argos.publishable"] == "true"
    assert recorded.data.tags["argos.python_version"] == "3.13.1"
    assert recorded.data.tags["argos.library.mlflow"] == "3.18.2"
    assert recorded.data.tags["argos.library.structlog"] == "26.1.0"
    assert recorded.data.tags["argos.gpu"] == "none"
    assert recorded.data.tags["argos.gpu_driver"] == "none"
    assert recorded.data.tags["argos.data_manifest_sha256"] == MANIFEST_HASH
    assert recorded.data.metrics["smoke_mean"] == 0.5
    assert recorded.data.metrics["duration_seconds"] >= 0.0


def test_files_live_under_the_data_folder(tmp_path: Path) -> None:
    with ExperimentTracker(tmp_path).run(metadata()):
        pass

    recorded = only_run(tmp_path)
    assert (tmp_path / "mlflow" / "mlflow.db").is_file()
    assert (tmp_path / "mlflow" / "artifacts").is_dir()
    assert recorded.info.artifact_uri is not None
    assert recorded.info.artifact_uri.startswith((tmp_path / "mlflow" / "artifacts").as_uri())


def test_nothing_is_created_outside_the_data_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    working = tmp_path / "working"
    working.mkdir()
    monkeypatch.chdir(working)

    with ExperimentTracker(tmp_path / "data").run(metadata()):
        pass

    assert list(working.iterdir()) == []


def test_run_with_uncommitted_changes_is_marked_not_publishable(tmp_path: Path) -> None:
    with ExperimentTracker(tmp_path).run(metadata(dirty=True)):
        pass

    recorded = only_run(tmp_path)
    assert recorded.data.tags["argos.git_dirty"] == "true"
    assert recorded.data.tags["argos.publishable"] == "false"
    assert recorded.info.status == "FINISHED"


def test_failed_run_is_marked_failed_and_still_has_its_duration(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="boom"), ExperimentTracker(tmp_path).run(metadata()):
        raise RuntimeError("boom")

    recorded = only_run(tmp_path)
    assert recorded.info.status == "FAILED"
    assert recorded.data.metrics["duration_seconds"] >= 0.0


def test_run_refused_by_mlflow_while_starting_is_marked_failed_with_its_duration(tmp_path: Path) -> None:
    refused = build_metadata("smoke", 7, {"bad$name": 1}, complete_collectors())

    with pytest.raises(MlflowException), ExperimentTracker(tmp_path).run(refused):
        pytest.fail("the run body must not start")

    recorded = only_run(tmp_path)
    assert recorded.info.status == "FAILED"
    assert recorded.data.metrics["duration_seconds"] >= 0.0


def fail_duration_metric(monkeypatch: pytest.MonkeyPatch) -> None:
    original = MlflowClient.log_metric

    def log_metric(self: MlflowClient, run_id: str, key: str, value: float, *args: Any, **options: Any) -> None:
        if key == "duration_seconds":
            raise MlflowException("duration refused")
        original(self, run_id, key, value, *args, **options)

    monkeypatch.setattr(MlflowClient, "log_metric", log_metric)


def test_failing_duration_does_not_hide_the_original_error_and_the_run_is_still_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fail_duration_metric(monkeypatch)

    with pytest.raises(RuntimeError, match="boom"), ExperimentTracker(tmp_path).run(metadata()):
        raise RuntimeError("boom")

    assert only_run(tmp_path).info.status == "FAILED"


def test_failing_duration_after_a_good_run_is_reported_and_the_run_is_marked_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fail_duration_metric(monkeypatch)

    with pytest.raises(MlflowException, match="duration refused"), ExperimentTracker(tmp_path).run(metadata()):
        pass

    assert only_run(tmp_path).info.status == "FAILED"


def test_deleted_experiment_is_refused_before_a_run_is_created_and_is_not_restored(tmp_path: Path) -> None:
    with ExperimentTracker(tmp_path).run(metadata()):
        pass
    client = client_for(tmp_path)
    experiment = client.get_experiment_by_name("argos")
    assert experiment is not None
    client.delete_experiment(experiment.experiment_id)

    with pytest.raises(ExperimentDeletedError), ExperimentTracker(tmp_path).run(metadata()):
        pytest.fail("the run body must not start")

    deleted = client.get_experiment(experiment.experiment_id)
    assert deleted.lifecycle_stage == "deleted"
    client.restore_experiment(experiment.experiment_id)
    assert len(client.search_runs([experiment.experiment_id])) == 1


def test_run_id_is_exposed_to_the_caller(tmp_path: Path) -> None:
    with ExperimentTracker(tmp_path).run(metadata()) as run:
        run_id = run.run_id

    assert only_run(tmp_path).info.run_id == run_id


def test_database_is_a_real_sqlite_file(tmp_path: Path) -> None:
    with ExperimentTracker(tmp_path).run(metadata()):
        pass

    with closing(sqlite3.connect(tmp_path / "mlflow" / "mlflow.db")) as connection:
        [(count,)] = connection.execute("select count(*) from runs").fetchall()
    assert count == 1


def test_an_evaluation_run_records_each_model_with_its_hash_and_the_contract_version(tmp_path: Path) -> None:
    fields = EvaluationFields((ModelFingerprint("rf-detr", "medium", "b" * 64),), "argos.vision.v1")
    evaluation = build_metadata("evaluation", 7, {"scenarios": 20}, complete_collectors(), fields)

    with ExperimentTracker(tmp_path).run(evaluation):
        pass

    recorded = only_run(tmp_path)
    assert recorded.data.tags["argos.run_type"] == "evaluation"
    assert recorded.data.tags["argos.model.rf-detr"] == "medium@" + "b" * 64
    assert recorded.data.tags["argos.contract_version"] == "argos.vision.v1"
