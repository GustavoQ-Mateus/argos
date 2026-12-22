import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.cli.notice import LANGUAGES, show_product_notice
from argos.cli.process_command import FAILURE_EXIT_CODE, INDEX_FOLDER, check_choice, check_identity
from argos.cli.search_render import render
from argos.contract.vision.v1 import vision_pb2
from argos.matching.adapters.search_contract import ModelReference, VideoReference, result_to_contract, result_to_json
from argos.matching.domain.ports import TextEncoder
from argos.matching.domain.search import Aggregation, SearchError, SearchOutcome, SearchParameters, search
from argos.platform.downloads import IntegrityError
from argos.platform.models import ModelMissingError
from argos.vision import IndexedVideo
from argos.vision.adapters.pinned_models import SIGLIP2_BASE_256
from argos.vision.adapters.sqlite_index import IndexFileError, SqliteIndex

MODELS_FOLDER = "models"
INDEX_SUFFIX = ".sqlite"
AGGREGATIONS = tuple(aggregation.value for aggregation in Aggregation)
PRECISIONS = ("fp32", "fp16")
DEFAULT_LANGUAGE = "pt-BR"
DEFAULT_LIMIT = 5
DEFAULT_AGGREGATION = Aggregation.MAX.value


@dataclass(frozen=True, slots=True)
class LoadedIndex:
    videos: tuple[IndexedVideo, ...]

    def load(self) -> tuple[IndexedVideo, ...]:
        return self.videos


def load_encoder(models_dir: Path, precision: str) -> TextEncoder:
    try:
        from argos.vision.adapters.siglip_text import SiglipTextEncoder
    except ImportError as error:
        raise SearchError("the model libraries are not installed, run: uv sync --locked --group gpu") from error
    return SiglipTextEncoder.load(models_dir, precision)


def find(
    context: typer.Context,
    text: Annotated[str, typer.Argument(help="What to look for, in Portuguese or English")],
    index: Annotated[list[str] | None, typer.Option(help="Index to search, repeatable. All of them by default")] = None,
    json_path: Annotated[Path | None, typer.Option("--json", help="Write the result as JSON, for argos play")] = None,
    limit: Annotated[int, typer.Option(min=1, help="Candidates on screen, the JSON keeps all")] = DEFAULT_LIMIT,
    aggregation: Annotated[str, typer.Option(help=f"One of {', '.join(AGGREGATIONS)}, for the crops")] = (
        DEFAULT_AGGREGATION
    ),
    language: Annotated[str, typer.Option(help=f"One of {', '.join(LANGUAGES)}")] = DEFAULT_LANGUAGE,
    precision: Annotated[str | None, typer.Option(help="Precision of the text model, the index one by default")] = None,
) -> None:
    show_product_notice()
    logger = structlog.get_logger()
    data_dir = settings_of(context).data_dir
    check_choice("language", language, LANGUAGES)
    check_choice("aggregation", aggregation, AGGREGATIONS)
    if precision is not None:
        check_choice("precision", precision, PRECISIONS)
    for name in index or []:
        check_identity("index", name)
    try:
        started = time.perf_counter()
        sources = [LoadedIndex(SqliteIndex(path).load()) for path in index_paths(data_dir / INDEX_FOLDER, index)]
        encoder = load_encoder(data_dir / MODELS_FOLDER, precision or recorded_precision(sources))
        opened = time.perf_counter()
        parameters = SearchParameters(Aggregation(aggregation), None)
        outcome = search(text, sources, encoder, parameters)
        answered = time.perf_counter()
        if json_path is not None:
            json_path.write_text(result_to_json(contract_of(outcome)) + "\n", encoding="utf-8")
    except (SearchError, IndexFileError, ModelMissingError, IntegrityError, OSError) as error:
        logger.error("search_failed", detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    listed = replace(outcome, candidates=outcome.candidates[:limit])
    for line in render(listed, language):
        typer.echo(line)
    logger.info(
        "search_finished",
        candidates=len(outcome.candidates),
        opening_seconds=round(opened - started, 3),
        search_seconds=round(answered - opened, 3),
    )


def index_paths(folder: Path, names: list[str] | None) -> list[Path]:
    paths = [folder / f"{name}{INDEX_SUFFIX}" for name in names] if names else sorted(folder.glob(f"*{INDEX_SUFFIX}"))
    if not paths:
        raise SearchError(f"there is no index in {INDEX_FOLDER}")
    return paths


def recorded_precision(sources: list[LoadedIndex]) -> str:
    for source in sources:
        for video in source.videos:
            for model in video.models:
                if model.name == SIGLIP2_BASE_256.name and model.precision is not None:
                    return model.precision
    raise SearchError("the indexes do not record the precision of the text model, pass --precision")


def contract_of(outcome: SearchOutcome) -> vision_pb2.SearchResult:
    videos = [
        VideoReference(
            video.camera_id, video.path, video.frames_per_second, video.width, video.height, video.duration_seconds
        )
        for video in outcome.videos
    ]
    models = [ModelReference(model.name, model.version, model.sha256 or "") for model in outcome.models]
    return result_to_contract(outcome.parsed, outcome.candidates, videos, models)
