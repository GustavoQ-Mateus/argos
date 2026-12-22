import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

import structlog
import typer

from argos.cli.context import settings_of
from argos.cli.notice import show_product_notice
from argos.platform.config import REPOSITORY_ROOT
from argos.platform.downloads import IntegrityError
from argos.platform.models import ModelMissingError
from argos.platform.tools import ToolError
from argos.vision.adapters.debug_report import REPORT_SUFFIX, write_debug_report
from argos.vision.adapters.ffmpeg_reader import VideoError
from argos.vision.adapters.limits_file import LimitsError, resolve_limits
from argos.vision.adapters.sqlite_index import IndexFileError, SqliteIndex
from argos.vision.domain.records import ProcessResult

DETECTOR_SIZES = ("nano", "small", "medium")
TRACKERS = ("ocsort", "bytetrack")
PRECISIONS = ("fp32", "fp16")
INDEX_FOLDER = "index"
DEFAULT_LIMITS_FILE = REPOSITORY_ROOT / "vision" / "limits.provisional.json"
FAILURE_EXIT_CODE = 1
IDENTITY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def process(
    context: typer.Context,
    video: Annotated[Path, typer.Argument(help="The video to process")],
    camera: Annotated[str, typer.Option(help="Identity of the camera that recorded the video")],
    detector: Annotated[str, typer.Option(help=f"One of {', '.join(DETECTOR_SIZES)}")],
    tracker: Annotated[str, typer.Option(help=f"One of {', '.join(TRACKERS)}")],
    precision: Annotated[str, typer.Option(help=f"One of {', '.join(PRECISIONS)}, for the detector")],
    siglip_precision: Annotated[str | None, typer.Option(help="Precision of the text and image model")] = None,
    limits_file: Annotated[Path, typer.Option(help="File with the limits and their origins")] = DEFAULT_LIMITS_FILE,
    set_limit: Annotated[list[str] | None, typer.Option("--set", help="Limit as name=value, repeatable")] = None,
    index_id: Annotated[str | None, typer.Option(help="Name of the index file, the camera by default")] = None,
) -> None:
    show_product_notice()
    logger = structlog.get_logger()
    data_dir = settings_of(context).data_dir
    try:
        check_identity("camera", camera)
        check_identity("index id", index_id or camera)
        check_choice("detector", detector, DETECTOR_SIZES)
        check_choice("tracker", tracker, TRACKERS)
        check_choice("precision", precision, PRECISIONS)
        check_choice("siglip precision", siglip_precision or precision, PRECISIONS)
        resolved = resolve_limits(limits_file, tracker, set_limit or [])
        index_path = data_dir / INDEX_FOLDER / f"{index_id or camera}.sqlite"
        logger.info("process_started", video=video.name, camera=camera, detector=detector, tracker=tracker)
        started = time.perf_counter()
        run_process = load_runner()
        result, peak = run_process(
            data_dir, video, camera, detector, tracker, precision, siglip_precision or precision, resolved
        )
        SqliteIndex(index_path).save(result.indexed)
        report_path = index_path.with_name(f"{index_path.stem}{REPORT_SUFFIX}")
        write_debug_report(report_path, result, resolved, peak, time.perf_counter() - started)
    except (LimitsError, VideoError, ModelMissingError, IntegrityError, ToolError, IndexFileError, OSError) as error:
        logger.error("process_failed", detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
    logger.info("process_finished", passages=len(result.indexed.passages), frames=result.frames)


def load_runner() -> Callable[..., tuple[ProcessResult, int | None]]:
    try:
        from argos.vision.assembly import run_process
    except ImportError as error:
        raise LimitsError("the model libraries are not installed, run: uv sync --locked --group gpu") from error
    return run_process


def check_choice(name: str, value: str, choices: tuple[str, ...]) -> None:
    if value not in choices:
        raise typer.BadParameter(f"the {name} must be one of {', '.join(choices)}")


def check_identity(name: str, value: str) -> None:
    if not IDENTITY.fullmatch(value):
        raise typer.BadParameter(f"the {name} may only have letters, digits, dots, hyphens and underscores")
