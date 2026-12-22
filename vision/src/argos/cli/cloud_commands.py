from collections.abc import Generator, Sequence
from contextlib import contextmanager
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.cli.scenario_registry import register_scenarios
from argos.platform.cloud import pricing, service
from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.redaction import redact
from argos.platform.cloud.runner import CommandRunner, SubprocessRunner
from argos.platform.config import REPOSITORY_ROOT
from argos.platform.manifest.store import DEFAULT_MANIFEST_PATH

PROJECT_ROOT = REPOSITORY_ROOT
MANIFEST_PATH = DEFAULT_MANIFEST_PATH
RUNNER: CommandRunner = SubprocessRunner()
FAILURE_EXIT_CODE = 1
FULL_SESSION_MINUTES = 360

app = typer.Typer(no_args_is_help=True, help="AWS session for the CARLA work")

Profile = Annotated[str | None, typer.Option(help="AWS CLI profile that assumes the argos-operator role")]


def echo(text: str) -> None:
    typer.echo(redact(text))


@contextmanager
def reported_errors() -> Generator[None]:
    try:
        yield
    except CloudError as error:
        structlog.get_logger().error("cloud_error", code=error.code, detail=error.message)
        raise typer.Exit(FAILURE_EXIT_CODE) from error


def cloud_context(context: typer.Context, profile: str | None) -> service.CloudContext:
    settings = settings_of(context)
    account = None if settings.aws_account_id is None else settings.aws_account_id.get_secret_value()
    return service.build_context(RUNNER, PROJECT_ROOT, settings.data_dir, MANIFEST_PATH, profile, account)


def show_cost(cost: pricing.Estimate) -> None:
    echo(
        f"{pricing.MACHINE_TYPE} with a {pricing.VOLUME_GB} GB disk and one public address: "
        f"US$ {cost.hourly_usd:.2f} per hour"
    )
    echo(f"At most {cost.hours:g} hours: US$ {cost.total_usd:.2f}")
    echo(f"Prices checked on {pricing.PRICE_DATE}: {' '.join(pricing.PRICE_SOURCES)}")


def show_problems(problems: Sequence[service.FileProblem]) -> None:
    for problem in problems:
        echo(f"{problem.reason}  {problem.name}")


@app.command("estimate")
def estimate(
    max_minutes: Annotated[int, typer.Option(help="Time limit of the session")] = FULL_SESSION_MINUTES,
) -> None:
    show_cost(pricing.estimate(max_minutes / service.MINUTES_PER_HOUR))


@app.command("up")
def up(
    context: typer.Context,
    run: Annotated[str, typer.Option(help="Tests to run on the machine, or none")] = "none",
    max_minutes: Annotated[int, typer.Option(help="The machine ends itself after this time")] = 360,
    idle_minutes: Annotated[int, typer.Option(help="The machine ends itself after this idle time")] = 30,
    profile: Profile = None,
) -> None:
    def confirm(plan: service.UpPlan) -> bool:
        echo(f"Account {plan.account}, region {plan.region}")
        show_cost(plan.estimate)
        echo(
            f"Tests: {plan.options.run_tests}. Ends after {plan.options.max_minutes} minutes, "
            f"or after {plan.options.idle_minutes} idle minutes."
        )
        echo(f"Zones, tried in this order when one has no capacity: {', '.join(plan.zones)}. Only one machine.")
        return typer.confirm("Create the machine and start paying for it?", default=False)

    def report_attempt(zone: str) -> None:
        echo(f"Creating the machine in zone {zone}.")

    with reported_errors():
        options = service.UpOptions(run, max_minutes, idle_minutes)
        zone = service.up(cloud_context(context, profile), options, confirm, report_attempt)
    if zone is None:
        echo("Nothing was created.")
        raise typer.Exit(FAILURE_EXIT_CODE)
    echo(
        f"Session created in zone {zone}. When it finishes: argos cloud fetch, argos cloud down, argos cloud leftovers."
    )


@app.command("fetch")
def fetch(context: typer.Context, profile: Profile = None) -> None:
    with reported_errors():
        session = cloud_context(context, profile)
        report = service.fetch(session)
    echo(f"{report.files} files downloaded and verified under data/{service.DATA_SUBFOLDER}.")
    damaged = [problem.name for problem in report.problems]
    for item in register_scenarios(session.data_dir, session.manifest_path, damaged):
        result = "registered in the manifest" if item.passed else "rejected, see report.json"
        echo(f"data/scenarios/{item.scenario} (seed {item.seed}, {item.usage}): {result}")
    if report.problems:
        show_problems(report.problems)
        raise typer.Exit(FAILURE_EXIT_CODE)


@app.command("down")
def down(
    context: typer.Context,
    delete_unfetched: Annotated[
        bool, typer.Option("--delete-unfetched", help="Destroy even if files would be lost, after confirming")
    ] = False,
    profile: Profile = None,
) -> None:
    def confirm_loss(problems: Sequence[service.FileProblem]) -> bool:
        echo("These would be lost:")
        show_problems(problems)
        return typer.confirm("Destroy the session and lose them?", default=False)

    with reported_errors():
        report = service.down(cloud_context(context, profile), delete_unfetched, confirm_loss)
    if not report.destroyed:
        echo("The session was not destroyed.")
        show_problems(report.problems)
        raise typer.Exit(FAILURE_EXIT_CODE)
    echo("Session destroyed.")


@app.command("leftovers")
def leftovers(context: typer.Context, profile: Profile = None) -> None:
    with reported_errors():
        resources = service.leftovers(cloud_context(context, profile))
    for resource in resources:
        label = "permanent" if resource.expected else "leftover"
        echo(f"{label:9}  {resource.kind}  {resource.name}")
    if not all(resource.expected for resource in resources):
        raise typer.Exit(FAILURE_EXIT_CODE)
