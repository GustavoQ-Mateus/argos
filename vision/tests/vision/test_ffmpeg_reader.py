import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from argos.platform.config import load_settings
from argos.platform.tools import ToolError, ffmpeg_tool, require_tool
from argos.vision.adapters import ffmpeg_reader
from argos.vision.adapters.ffmpeg_reader import (
    MAX_DURATION_SECONDS,
    FfmpegReader,
    VideoError,
    VideoProperties,
    check_build,
    check_file,
    properties_from_probe,
)


def probe(codec: str = "vp9", width: int = 1920, height: int = 1080, rate: str = "30/1", seconds: str = "45.0") -> Any:
    stream = {"codec_type": "video", "codec_name": codec, "width": width, "height": height, "avg_frame_rate": rate}
    return {"streams": [stream], "format": {"duration": seconds}}


def test_the_properties_of_the_video_come_from_the_probe() -> None:
    assert properties_from_probe(probe(rate="30000/1001")) == VideoProperties(1920, 1080, 30000 / 1001, 45.0)


@pytest.mark.parametrize(
    ("document", "reason"),
    [
        (probe(codec="h264"), "codec"),
        (probe(width=8000), "resolution"),
        (probe(height=0), "resolution"),
        (probe(rate="0/0"), "frame rate"),
        (probe(rate="240/1"), "frame rate"),
        (probe(seconds=str(MAX_DURATION_SECONDS + 1)), "duration"),
        (probe(seconds="N/A"), "duration"),
        ({"streams": [], "format": {"duration": "1"}}, "video stream"),
    ],
)
def test_a_video_outside_the_limits_is_refused(document: Mapping[str, Any], reason: str) -> None:
    with pytest.raises(VideoError, match=reason):
        properties_from_probe(document)


@pytest.mark.parametrize("flag", ["--enable-gpl", "--enable-nonfree"])
def test_a_build_with_gpl_or_non_free_parts_is_refused(flag: str) -> None:
    with pytest.raises(VideoError, match=flag):
        check_build(f"ffmpeg version 8\nconfiguration: --enable-version3 {flag} --enable-libvpx\n")


def test_an_lgpl_build_is_accepted() -> None:
    check_build("ffmpeg version 8\nconfiguration: --enable-version3 --enable-libvpx\n")


def test_a_program_that_does_not_show_its_configuration_is_refused() -> None:
    with pytest.raises(VideoError, match="configuration"):
        check_build("something else\n")


def test_only_the_expected_file_type_is_opened(tmp_path: Path) -> None:
    video = tmp_path / "video.mp4"
    video.write_bytes(b"x")

    with pytest.raises(VideoError, match="webm"):
        check_file(video)


def test_a_file_larger_than_the_limit_is_refused(tmp_path: Path) -> None:
    video = tmp_path / "video.webm"
    video.write_bytes(b"12345")

    with pytest.raises(VideoError, match="size"):
        check_file(video, max_bytes=4)


def test_a_file_that_is_not_there_is_refused(tmp_path: Path) -> None:
    with pytest.raises(VideoError, match="not a file"):
        check_file(tmp_path / "missing.webm")


@pytest.fixture(scope="module")
def programs() -> Mapping[str, Path]:
    try:
        return require_tool(ffmpeg_tool(), load_settings().data_dir)
    except ToolError as error:
        pytest.skip(str(error))


@pytest.fixture(scope="module")
def reader(programs: Mapping[str, Path]) -> FfmpegReader:
    return FfmpegReader.from_programs(programs)


@pytest.fixture(scope="module")
def red_video(programs: Mapping[str, Path], tmp_path_factory: pytest.TempPathFactory) -> Path:
    video = tmp_path_factory.mktemp("video") / "red.webm"
    command = [next(path for name, path in programs.items() if name.startswith("ffmpeg")), "-loglevel", "error"]
    source = ["-f", "lavfi", "-i", "color=c=red:size=320x180:rate=10", "-t", "2"]
    subprocess.run([*command, *source, "-c:v", "libvpx-vp9", str(video)], check=True, timeout=120)
    return video


@pytest.mark.integration
def test_every_frame_of_the_video_is_read_once_in_red_green_blue(reader: FfmpegReader, red_video: Path) -> None:
    properties = reader.properties(red_video)

    frames = list(reader.frames(red_video))

    assert (properties.width, properties.height, properties.frames_per_second) == (320, 180, 10)
    assert len(frames) == 20
    assert frames[0].shape == (180, 320, 3)
    red, green, blue = frames[0][90, 160].tolist()
    assert red > 240
    assert green < 15
    assert blue < 15


@pytest.mark.integration
def test_frames_can_be_delivered_in_the_size_of_a_window(reader: FfmpegReader, red_video: Path) -> None:
    frame = next(iter(reader.frames(red_video, (160, 90))))

    assert frame.shape == (90, 160, 3)


@pytest.mark.integration
def test_a_file_that_is_not_a_video_is_refused(reader: FfmpegReader, tmp_path: Path) -> None:
    broken = tmp_path / "broken.webm"
    broken.write_bytes(b"not a video at all")

    with pytest.raises(VideoError):
        reader.properties(broken)


@pytest.mark.integration
def test_a_read_that_takes_too_long_is_stopped(programs: Mapping[str, Path], red_video: Path) -> None:
    impatient = FfmpegReader.from_programs(programs, read_timeout_seconds=0.0)

    with pytest.raises(VideoError, match="too long"):
        list(impatient.frames(red_video))


@pytest.mark.integration
def test_the_time_the_consumer_takes_does_not_count_against_the_read_limit(
    programs: Mapping[str, Path], red_video: Path
) -> None:
    reader = FfmpegReader.from_programs(programs, read_timeout_seconds=2.0)
    frames = 0

    for _ in reader.frames(red_video):
        frames += 1
        time.sleep(0.15)

    assert frames == 20


@pytest.mark.integration
def test_a_decoder_that_stops_sending_frames_is_killed(
    programs: Mapping[str, Path], red_video: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    impatient = FfmpegReader.from_programs(programs, read_timeout_seconds=0.5)
    start_process = subprocess.Popen
    silent = [sys.executable, "-c", "import time; time.sleep(60)"]

    def properties(video: Path) -> VideoProperties:
        return VideoProperties(320, 180, 10.0, 2.0)

    def stalled(command: list[str], stdout: int, stderr: object) -> subprocess.Popen[bytes]:
        return start_process(silent, stdout=stdout)

    monkeypatch.setattr(impatient, "properties", properties)
    monkeypatch.setattr(ffmpeg_reader.subprocess, "Popen", stalled)
    started = time.monotonic()

    with pytest.raises(VideoError, match="too long"):
        list(impatient.frames(red_video))

    assert time.monotonic() - started < 30
