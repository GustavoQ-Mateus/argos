import structlog
import typer

from argos.cli.context import settings_of
from argos.platform.downloads import IntegrityError
from argos.platform.manifest.errors import ManifestError
from argos.platform.manifest.service import NewEntry, add_file
from argos.platform.manifest.store import DEFAULT_MANIFEST_PATH
from argos.platform.models import fetch_model
from argos.vision.adapters.pinned_models import PINNED_MODELS

MANIFEST_PATH = DEFAULT_MANIFEST_PATH
MODELS_FOLDER = "models"
FAILURE_EXIT_CODE = 1

app = typer.Typer(no_args_is_help=True, help="Model weights, pinned by hash and listed in the data manifest")


@app.command("fetch")
def fetch(context: typer.Context) -> None:
    data_dir = settings_of(context).data_dir
    logger = structlog.get_logger()
    try:
        for model in PINNED_MODELS:
            logger.info("model_fetch_started", model=model.name)
            folder = fetch_model(model, data_dir / MODELS_FOLDER)
            for file in model.files:
                entry = NewEntry(model.origin, model.license, source_url=file.url)
                add_file(MANIFEST_PATH, data_dir, folder / file.name, entry)
            logger.info("model_ready", model=model.name, version=model.version)
    except (IntegrityError, ManifestError, OSError) as error:
        logger.error("model_fetch_failed", detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
