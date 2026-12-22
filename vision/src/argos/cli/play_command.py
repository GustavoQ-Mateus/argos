from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Protocol

import structlog
import typer

from argos.cli.context import settings_of
from argos.cli.notice import LANGUAGES, show_product_notice
from argos.cli.player.frames import FrameQueue
from argos.cli.player.geometry import PHOTO_HEIGHT, Geometry, decode_size, window_size
from argos.cli.player.photo import Photo, best_box, frame_at, make_photo
from argos.cli.player.selection import PlayerInputError, Selection, load_selection
from argos.cli.process_command import FAILURE_EXIT_CODE, check_choice
from argos.cli.search_command import DEFAULT_LANGUAGE
from argos.platform.tools import ToolError
from argos.vision.adapters.ffmpeg_reader import FfmpegReader, VideoError, VideoProperties
from argos.vision.domain.video import Frame

DEFAULT_WIDTH = 1920
MINIMUM_WIDTH = 320
MAXIMUM_WIDTH = 3840
FRAME_RATE_TOLERANCE = 0.001


class FrameReader(Protocol):
    def properties(self, video: Path) -> VideoProperties: ...

    def frames(self, video: Path, size: tuple[int, int]) -> Iterator[Frame]: ...


def load_reader(data_dir: Path) -> FrameReader:
    return FfmpegReader.from_data_dir(data_dir)


def run_window(
    selection: Selection, language: str, size: tuple[int, int], frames: FrameQueue, photo: Photo | None
) -> None:
    try:
        import tkinter

        from argos.cli.player.window import PlayerWindow
    except ImportError as error:
        raise PlayerInputError("the player needs tkinter, which this Python does not have") from error
    try:
        PlayerWindow(selection, language, size, frames, photo=photo).run()
    except tkinter.TclError as error:
        raise PlayerInputError(f"the window could not open: {error}") from error


def play(
    context: typer.Context,
    result: Annotated[Path, typer.Argument(help="The JSON written by argos search --json")],
    candidate: Annotated[int, typer.Option(min=1, help="Position of the candidate to show")] = 1,
    language: Annotated[str, typer.Option(help=f"One of {', '.join(LANGUAGES)}")] = DEFAULT_LANGUAGE,
    width: Annotated[int, typer.Option(min=MINIMUM_WIDTH, max=MAXIMUM_WIDTH, help="Width of the window")] = (
        DEFAULT_WIDTH
    ),
    video: Annotated[Path | None, typer.Option(help="The original video, when it is not in the data folder")] = None,
) -> None:
    show_product_notice()
    check_choice("language", language, LANGUAGES)
    data_dir = settings_of(context).data_dir
    try:
        selection = load_selection(result, candidate)
        video_path = resolve_video(data_dir, selection, video)
        reader = load_reader(data_dir)
        check_same_video(reader.properties(video_path), selection)
        size = window_size(width)
        photo = prepare_photo(reader, video_path, selection, size)
        frames = FrameQueue(reader.frames(video_path, decode_size(size, selection.frame_size)))
        run_window(selection, language, size, frames, photo)
    except (PlayerInputError, VideoError, ToolError, OSError) as error:
        structlog.get_logger().error("play_failed", detail=str(error))
        raise typer.Exit(FAILURE_EXIT_CODE) from error


def prepare_photo(reader: FrameReader, video: Path, selection: Selection, size: tuple[int, int]) -> Photo | None:
    best = best_box(selection.boxes, selection.frame_size)
    if best is None:
        return None
    frame = frame_at(reader.frames(video, selection.frame_size), best.frame_index)
    if frame is None:
        return None
    geometry = Geometry(size)
    return make_photo(frame, best.box, (geometry.column.width - 1, geometry.edge(PHOTO_HEIGHT)))


def resolve_video(data_dir: Path, selection: Selection, given: Path | None) -> Path:
    if given is not None:
        return given
    root = data_dir.resolve()
    path = (root / selection.video_path).resolve()
    if not path.is_relative_to(root):
        raise PlayerInputError("the video of the result is outside the data folder, point to it with --video")
    if not path.is_file():
        raise PlayerInputError(f"the video {selection.video_path} is not in the data folder, point to it with --video")
    return path


def check_same_video(properties: VideoProperties, selection: Selection) -> None:
    same_size = (properties.width, properties.height) == selection.frame_size
    same_rate = abs(properties.frames_per_second - selection.frames_per_second) <= FRAME_RATE_TOLERANCE
    if not (same_size and same_rate):
        raise PlayerInputError("this video is not the one the result was made for, its size or rate differs")
