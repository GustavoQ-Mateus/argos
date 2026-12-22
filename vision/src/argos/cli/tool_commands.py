import structlog
import typer

from argos.cli.context import settings_of
from argos.platform.downloads import IntegrityError
from argos.platform.tools import ToolError, buf_tool, fetch_tool, ffmpeg_tool

FAILURE_EXIT_CODE = 1

app = typer.Typer(no_args_is_help=True, help="Programs that run beside Argos, pinned by hash")


@app.command("fetch")
def fetch(context: typer.Context) -> None:
    data_dir = settings_of(context).data_dir
    logger = structlog.get_logger()
    try:
        for tool in (ffmpeg_tool(), buf_tool()):
            logger.info("tool_fetch_started", tool=tool.name)
            paths = fetch_tool(tool, data_dir)
            logger.info("tool_ready", tool=tool.name, programs=sorted(paths))
    except (ToolError, IntegrityError, OSError) as error:
        logger.error("tool_fetch_failed", detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error
