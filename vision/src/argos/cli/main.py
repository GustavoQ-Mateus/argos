import structlog
import typer

from argos.cli import (
    cloud_commands,
    evaluate_command,
    experiment_commands,
    manifest_commands,
    model_commands,
    play_command,
    process_command,
    scenario_commands,
    search_command,
    tool_commands,
    validate_command,
)
from argos.cli.context import settings_of
from argos.platform.config import REPOSITORY_ROOT, ConfigurationError, load_settings
from argos.platform.logs import configure_logging

PROJECT_ROOT = REPOSITORY_ROOT
CONFIGURATION_ERROR_EXIT_CODE = 2

app = typer.Typer(no_args_is_help=True, add_completion=False, help="Argos command line")
app.add_typer(manifest_commands.app, name="data")
app.add_typer(experiment_commands.app, name="experiment")
app.add_typer(cloud_commands.app, name="cloud")
app.add_typer(tool_commands.app, name="tools")
app.add_typer(model_commands.app, name="models")
app.add_typer(scenario_commands.app, name="scenarios")
app.command("process")(process_command.process)
app.command("search")(search_command.find)
app.command("play")(play_command.play)
app.command("validate-models")(validate_command.validate_models)
app.command("evaluate")(evaluate_command.evaluate)


@app.callback()
def start(context: typer.Context) -> None:
    try:
        context.obj = load_settings(PROJECT_ROOT)
    except ConfigurationError as error:
        configure_logging("INFO")
        variables = [problem.variable for problem in error.problems]
        structlog.get_logger().error("configuration_invalid", variables=variables, detail=str(error))
        raise typer.Exit(CONFIGURATION_ERROR_EXIT_CODE) from error
    configure_logging(settings_of(context).log_level)
