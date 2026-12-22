import time
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import structlog
from mlflow import MlflowClient

from argos.platform.experiments.metadata import RunMetadata
from argos.platform.logs import bind_run_id

EXPERIMENT_NAME = "argos"
TAG_PREFIX = "argos."
MLFLOW_DIRECTORY = "mlflow"
DATABASE_FILE = "mlflow.db"
ARTIFACTS_DIRECTORY = "artifacts"
DURATION_METRIC = "duration_seconds"
FINISHED = "FINISHED"
FAILED = "FAILED"
DELETED = "deleted"
MILLISECONDS_PER_SECOND = 1000


class ExperimentDeletedError(Exception):
    def __init__(self) -> None:
        super().__init__(f"the experiment {EXPERIMENT_NAME} was deleted and must be restored in the MLflow screen")


def mlflow_directory(data_dir: Path) -> Path:
    return data_dir / MLFLOW_DIRECTORY


def artifacts_directory(data_dir: Path) -> Path:
    return mlflow_directory(data_dir) / ARTIFACTS_DIRECTORY


def tracking_uri(data_dir: Path) -> str:
    return f"sqlite:///{(mlflow_directory(data_dir) / DATABASE_FILE).as_posix()}"


def tags_of(metadata: RunMetadata) -> dict[str, str]:
    tags = {
        "run_type": metadata.run_type,
        "git_commit": metadata.git_commit,
        "git_dirty": str(metadata.git_dirty).lower(),
        "publishable": str(metadata.publishable).lower(),
        "python_version": metadata.python_version,
        "gpu": metadata.gpu,
        "gpu_driver": metadata.gpu_driver,
        "data_manifest_sha256": metadata.data_manifest_sha256,
    }
    tags.update({f"library.{name}": version for name, version in metadata.libraries.items()})
    if metadata.evaluation is not None:
        tags["contract_version"] = metadata.evaluation.contract_version
        tags.update({f"model.{model.name}": f"{model.version}@{model.sha256}" for model in metadata.evaluation.models})
    return {TAG_PREFIX + name: value for name, value in tags.items()}


def record_duration(client: MlflowClient, run_id: str, started: float) -> Exception | None:
    try:
        client.log_metric(run_id, DURATION_METRIC, time.perf_counter() - started)
    except Exception as error:
        structlog.get_logger().error("experiment_duration_not_recorded", error_type=type(error).__name__)
        return error
    return None


@dataclass(frozen=True, slots=True)
class RunHandle:
    run_id: str
    _client: MlflowClient

    def log_metrics(self, metrics: Mapping[str, float]) -> None:
        for name, value in metrics.items():
            self._client.log_metric(self.run_id, name, value)


class ExperimentTracker:
    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir

    @contextmanager
    def run(self, metadata: RunMetadata) -> Generator[RunHandle]:
        client = self._open_client()
        run_id = client.create_run(self._experiment_id(client), tags=tags_of(metadata)).info.run_id
        started = time.perf_counter()
        status = FINISHED
        try:
            duration_error: Exception | None = None
            try:
                bind_run_id(run_id)
                client.log_param(run_id, "seed", metadata.seed)
                for name, value in metadata.parameters.items():
                    client.log_param(run_id, name, value)
                yield RunHandle(run_id, client)
            except BaseException:
                status = FAILED
                raise
            finally:
                duration_error = record_duration(client, run_id, started)
            if duration_error is not None:
                status = FAILED
                raise duration_error
        finally:
            client.set_terminated(run_id, status, int(time.time() * MILLISECONDS_PER_SECOND))
            structlog.get_logger().info("experiment_finished", status=status)

    def _open_client(self) -> MlflowClient:
        artifacts_directory(self._data_dir).mkdir(parents=True, exist_ok=True)
        uri = tracking_uri(self._data_dir)
        return MlflowClient(tracking_uri=uri, registry_uri=uri)

    def _experiment_id(self, client: MlflowClient) -> str:
        existing = client.get_experiment_by_name(EXPERIMENT_NAME)
        if existing is not None and existing.lifecycle_stage == DELETED:
            raise ExperimentDeletedError
        if existing is not None:
            return existing.experiment_id
        return client.create_experiment(EXPERIMENT_NAME, artifact_location=artifacts_directory(self._data_dir).as_uri())
