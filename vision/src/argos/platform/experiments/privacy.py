import os

MLFLOW_ENVIRONMENT = {
    "MLFLOW_DISABLE_TELEMETRY": "true",
    "DO_NOT_TRACK": "true",
    "MLFLOW_DISABLE_AGENT_HINT": "1",
}
IN_PROCESS_ENVIRONMENT = {**MLFLOW_ENVIRONMENT, "MLFLOW_CONFIGURE_LOGGING": "false"}


def configure_mlflow_environment() -> None:
    os.environ.update(IN_PROCESS_ENVIRONMENT)
