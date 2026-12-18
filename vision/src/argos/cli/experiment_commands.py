import os
import subprocess
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.platform.experiments.collectors import Collectors

FAILURE_EXIT_CODE = 1
DEFAULT_UI_PORT = 5000

app = typer.Typer(no_args_is_help=True, help="Experiment tracking")


def build_collectors() -> Collectors:
    from argos.platform.experiments.collectors import default_collectors

    return default_collectors()


@app.command("smoke")
def smoke(
    context: typer.Context,
    seed: Annotated[int, typer.Option(min=0, help="Seed of the small repeatable calculation")],
) -> None:
    from argos.platform.experiments.metadata import MissingRequiredFieldsError
    from argos.platform.experiments.service import execute_smoke
    from argos.platform.experiments.tracker import ExperimentDeletedError, ExperimentTracker

    logger = structlog.get_logger()
    try:
        run_id = execute_smoke(seed, ExperimentTracker(settings_of(context).data_dir), build_collectors())
    except MissingRequiredFieldsError as error:
        logger.error("experiment_refused", fields=list(error.fields))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    except ExperimentDeletedError as error:
        logger.error("experiment_deleted", detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    except Exception as error:
        logger.error("experiment_failed", error_type=type(error).__name__)
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    logger.info("experiment_recorded", recorded_run_id=run_id)


@app.command("ui")
def ui(
    context: typer.Context,
    port: Annotated[int, typer.Option(min=1, max=65535, help="Port on 127.0.0.1")] = DEFAULT_UI_PORT,
) -> None:
    from argos.platform.experiments.tracker import artifacts_directory
    from argos.platform.experiments.ui import LOCAL_HOST, ui_arguments, ui_environment

    data_dir = settings_of(context).data_dir
    try:
        artifacts_directory(data_dir).mkdir(parents=True, exist_ok=True)
    except OSError as error:
        structlog.get_logger().error("data_dir_not_writable", error_type=type(error).__name__)
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    structlog.get_logger().info("experiment_ui_starting", address=f"http://{LOCAL_HOST}:{port}")
    try:
        completed = subprocess.run(ui_arguments(data_dir, port), env=ui_environment(os.environ), check=False)
    except KeyboardInterrupt:
        return
    if completed.returncode != 0:
        raise typer.Exit(FAILURE_EXIT_CODE)
