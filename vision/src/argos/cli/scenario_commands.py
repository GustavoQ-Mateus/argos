import typer

from argos.cli.context import settings_of
from argos.cli.scenario_registry import SCENARIOS_FOLDER
from argos.evaluation.generator.pending import backlog
from argos.platform.config import REPOSITORY_ROOT

DEFINITIONS_PATH = REPOSITORY_ROOT / "vision" / "scenarios"

app = typer.Typer(no_args_is_help=True, help="Simulated scenarios")


@app.callback()
def scenarios() -> None:
    pass


@app.command("pending")
def pending(context: typer.Context) -> None:
    found = backlog(DEFINITIONS_PATH, settings_of(context).data_dir / SCENARIOS_FOLDER)
    for scenario, problems in found.rejected.items():
        typer.echo(
            f"{scenario} was rejected, change its seed before generating it again: {'; '.join(problems)}", err=True
        )
    if not found.to_generate:
        typer.echo("No scenario is waiting to be generated.", err=True)
        return
    typer.echo(",".join(found.to_generate))
