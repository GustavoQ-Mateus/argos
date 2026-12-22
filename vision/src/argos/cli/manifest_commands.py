from pathlib import Path
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.platform.manifest.errors import ManifestError
from argos.platform.manifest.model import Usage
from argos.platform.manifest.service import NewEntry, add_file, verify_manifest
from argos.platform.manifest.store import DEFAULT_MANIFEST_PATH, read_manifest

MANIFEST_PATH = DEFAULT_MANIFEST_PATH
FAILURE_EXIT_CODE = 1

app = typer.Typer(no_args_is_help=True, help="Manifest of the files under the data folder")


def fail(error: ManifestError) -> typer.Exit:
    structlog.get_logger().error("manifest_error", code=error.code, detail=error.message)
    return typer.Exit(FAILURE_EXIT_CODE)


@app.command("add")
def add(
    context: typer.Context,
    file: Annotated[Path, typer.Argument(help="File inside the data folder")],
    origin: Annotated[str, typer.Option(help="Where the file came from")],
    license: Annotated[str, typer.Option(help="License of the file")],
    source_url: Annotated[str | None, typer.Option(help="Where it was downloaded from")] = None,
    scenario: Annotated[str | None, typer.Option(help="Scenario that generated it")] = None,
    seed: Annotated[int | None, typer.Option(help="Seed of the scenario")] = None,
    usage: Annotated[Usage | None, typer.Option(help="training, validation, evaluation or showcase")] = None,
) -> None:
    entry = NewEntry(origin, license, source_url, scenario, seed, usage)
    try:
        recorded = add_file(MANIFEST_PATH, settings_of(context).data_dir, file, entry)
    except ManifestError as error:
        raise fail(error) from error
    structlog.get_logger().info("manifest_file_registered", path=recorded.path, sha256=recorded.sha256)


@app.command("verify")
def verify(context: typer.Context) -> None:
    try:
        manifest = read_manifest(MANIFEST_PATH)
    except ManifestError as error:
        raise fail(error) from error
    problems = verify_manifest(manifest, settings_of(context).data_dir)
    logger = structlog.get_logger()
    for problem in problems:
        logger.error("manifest_problem", path=problem.path, problem=problem.kind)
    if problems:
        raise typer.Exit(FAILURE_EXIT_CODE)
    logger.info("manifest_verified", files=len(manifest.files))
