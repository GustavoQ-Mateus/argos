from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest

from argos.evaluation.adapters.ffmpeg_sink import VideoSink, require_encoder
from argos.platform.config import load_settings
from argos.platform.tools import ToolError, ffmpeg_tool, require_tool
from argos.vision.adapters.ffmpeg_reader import FfmpegReader

WIDTH, HEIGHT, FRAMES, FRAMES_PER_SECOND = 320, 180, 30, 10


@pytest.fixture(scope="module")
def programs() -> Mapping[str, Path]:
    try:
        return require_tool(ffmpeg_tool(), load_settings().data_dir)
    except ToolError as error:
        pytest.skip(str(error))


@pytest.mark.integration
def test_the_pinned_ffmpeg_has_the_encoder_the_sink_needs(programs: Mapping[str, Path]) -> None:
    require_encoder(next(path for name, path in programs.items() if name.startswith("ffmpeg")))


@pytest.mark.integration
def test_frames_written_in_blue_green_red_order_are_read_back_with_the_same_colors(
    programs: Mapping[str, Path], tmp_path: Path
) -> None:
    encoder = next(path for name, path in programs.items() if name.startswith("ffmpeg"))
    video = tmp_path / "video.webm"
    frame = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
    frame[:, :] = (200, 100, 20, 255)

    sink = VideoSink(encoder, video, WIDTH, HEIGHT, FRAMES_PER_SECOND)
    for _ in range(FRAMES):
        sink.write(frame.tobytes())
    sink.finish()

    reader = FfmpegReader.from_programs(programs)
    properties = reader.properties(video)
    frames = list(reader.frames(video))
    assert (properties.width, properties.height, properties.frames_per_second) == (WIDTH, HEIGHT, FRAMES_PER_SECOND)
    assert len(frames) == FRAMES
    assert np.allclose(frames[0][HEIGHT // 2, WIDTH // 2], (20, 100, 200), atol=6)
