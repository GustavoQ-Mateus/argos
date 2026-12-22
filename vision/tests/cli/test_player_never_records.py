import subprocess
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from argos.cli import play_command
from argos.cli.player.frames import FrameQueue
from argos.cli.player.selection import PlayerComparison, Selection
from argos.matching.domain.comparison import Outcome
from argos.platform.config import load_settings
from argos.platform.tools import ToolError, ffmpeg_tool, require_tool
from argos.vision import BoundingBox, Feature, TrackedBox
from argos.vision.adapters.ffmpeg_reader import FfmpegReader

PLAYER_SOURCES = [*Path(play_command.__file__).parent.joinpath("player").glob("*.py"), Path(play_command.__file__)]
ENCODER_WORDS = ("-c:v", "-vcodec", "libvpx", "libx264", "h264", "VideoWriter", "-f webm", "-f mp4")
SIZE = (320, 180)
FRAMES_PER_SECOND = 10.0


@pytest.fixture(scope="module")
def programs() -> Mapping[str, Path]:
    try:
        return require_tool(ffmpeg_tool(), load_settings().data_dir)
    except ToolError as error:
        pytest.skip(str(error))


@pytest.fixture(scope="module")
def video(programs: Mapping[str, Path], tmp_path_factory: pytest.TempPathFactory) -> Path:
    target = tmp_path_factory.mktemp("video") / "red.webm"
    command = [next(path for name, path in programs.items() if name.startswith("ffmpeg")), "-loglevel", "error"]
    source = ["-f", "lavfi", "-i", "color=c=red:size=320x180:rate=10", "-t", "1"]
    subprocess.run([*command, *source, "-c:v", "libvpx-vp9", str(target)], check=True, timeout=120)
    return target


def test_no_code_of_the_player_writes_a_video_or_starts_a_program() -> None:
    for source in PLAYER_SOURCES:
        text = source.read_text(encoding="utf-8")

        assert "subprocess" not in text, source.name
        assert not any(word in text for word in ENCODER_WORDS), source.name


@pytest.mark.integration
def test_the_only_output_of_the_decoder_the_player_starts_is_raw_frames_into_the_pipe(
    programs: Mapping[str, Path], video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands: list[list[str]] = []
    original = subprocess.Popen

    def spy(command: list[str], *arguments: Any, **keywords: Any) -> "subprocess.Popen[Any]":
        commands.append(command)
        return original(command, *arguments, **keywords)

    monkeypatch.setattr(subprocess, "Popen", spy)

    frames = list(FfmpegReader.from_programs(programs).frames(video, SIZE))

    decoders = [command for command in commands if "rawvideo" in command]
    assert len(frames) == 10
    assert len(decoders) == 1
    decoder = decoders[0]
    assert decoder[-5:] == ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    assert decoder.count("-") == 1
    assert decoder.count("-i") == 1
    assert not any(word in " ".join(command) for command in commands for word in ENCODER_WORDS)


def selection() -> Selection:
    boxes = tuple(TrackedBox(index, index / 10, BoundingBox(40, 40, 120, 80), 0.9) for index in range(2, 7))
    comparisons = (PlayerComparison(Feature.COLOR, Outcome.MATCHED, 0.9, None),)
    return Selection("red.webm", "cam0", FRAMES_PER_SECOND, SIZE, "cam0-p1", 1, 0.9, boxes, comparisons)


@pytest.mark.integration
def test_the_window_shows_the_frames_of_the_video_in_order_and_closes_at_the_end(
    programs: Mapping[str, Path], video: Path
) -> None:
    tkinter = pytest.importorskip("tkinter")
    from argos.cli.player.window import PlayerWindow

    reader = FfmpegReader.from_programs(programs)
    window = PlayerWindow(selection(), "en", SIZE, FrameQueue(reader.frames(video, SIZE)), credits_seconds=0.1)

    try:
        window.run()
    except tkinter.TclError as error:
        pytest.skip(f"no screen to open a window: {error}")

    assert window.shown == sorted(window.shown)
    assert window.shown[0] == 0
    assert len(window.shown) >= 5
    assert window.shown[-1] == 9
    assert window.credits is not None
