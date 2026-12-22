import json
import subprocess
import tempfile
import threading
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Self

import numpy as np
import numpy.typing as npt

from argos.platform.tools import ffmpeg_tool, require_tool

VIDEO_SUFFIX = ".webm"
VIDEO_DEMUXER = "matroska"
ALLOWED_CODECS = ("vp9",)
MAX_FILE_BYTES = 2 * 1024**3
MAX_DURATION_SECONDS = 600.0
MAX_WIDTH = 3840
MAX_HEIGHT = 2160
MAX_FRAMES_PER_SECOND = 60.0
PROBE_TIMEOUT_SECONDS = 30.0
READ_TIMEOUT_SECONDS = 900.0
FORBIDDEN_BUILD_FLAGS = ("--enable-gpl", "--enable-nonfree")
CHANNELS = 3

Frame = npt.NDArray[np.uint8]


class VideoError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class VideoProperties:
    width: int
    height: int
    frames_per_second: float
    duration_seconds: float


def check_build(version_output: str) -> None:
    lines = version_output.split("\n")
    configuration = next((line for line in lines if line.startswith("configuration:")), None)
    if configuration is None:
        raise VideoError("the program does not show its build configuration, so it was not used")
    for flag in FORBIDDEN_BUILD_FLAGS:
        if flag in configuration.split():
            raise VideoError(f"this FFmpeg was built with {flag}, so it was not used")


def check_file(video: Path, max_bytes: int = MAX_FILE_BYTES) -> None:
    if not video.is_file():
        raise VideoError(f"{video.name} is not a file")
    if video.suffix.lower() != VIDEO_SUFFIX:
        raise VideoError(f"{video.name} is not a {VIDEO_SUFFIX.removeprefix('.')} video")
    if video.stat().st_size > max_bytes:
        raise VideoError(f"{video.name} is over the size limit of {max_bytes} bytes")


def positive_number(text: object, what: str) -> float:
    try:
        value = float(Fraction(str(text)))
    except (ValueError, ZeroDivisionError) as error:
        raise VideoError(f"the video has no valid {what}") from error
    if value <= 0:
        raise VideoError(f"the video has no valid {what}")
    return value


def properties_from_probe(document: Mapping[str, Any]) -> VideoProperties:
    stream = next((item for item in document.get("streams", []) if item.get("codec_type") == "video"), None)
    if stream is None:
        raise VideoError("there is no video stream")
    if stream.get("codec_name") not in ALLOWED_CODECS:
        raise VideoError(f"the codec must be one of {', '.join(ALLOWED_CODECS)}")
    width, height = int(stream.get("width", 0)), int(stream.get("height", 0))
    if not (0 < width <= MAX_WIDTH and 0 < height <= MAX_HEIGHT):
        raise VideoError(f"the resolution must be at most {MAX_WIDTH}x{MAX_HEIGHT}")
    rate = positive_number(stream.get("avg_frame_rate"), "frame rate")
    if rate > MAX_FRAMES_PER_SECOND:
        raise VideoError(f"the frame rate must be at most {MAX_FRAMES_PER_SECOND:.0f} frames per second")
    duration = positive_number(document.get("format", {}).get("duration"), "duration")
    if duration > MAX_DURATION_SECONDS:
        raise VideoError(f"the duration must be at most {MAX_DURATION_SECONDS:.0f} seconds")
    return VideoProperties(width, height, rate, duration)


def input_arguments(video: Path) -> list[str]:
    return ["-protocol_whitelist", "file,pipe", "-f", VIDEO_DEMUXER, "-i", f"file:{video.resolve().as_posix()}"]


class FfmpegReader:
    def __init__(self, ffmpeg: Path, ffprobe: Path, read_timeout_seconds: float = READ_TIMEOUT_SECONDS) -> None:
        check_build(self._run([str(ffmpeg), "-hide_banner", "-version"], "ffmpeg"))
        self._ffmpeg = ffmpeg
        self._ffprobe = ffprobe
        self._read_timeout_seconds = read_timeout_seconds

    @classmethod
    def from_programs(cls, programs: Mapping[str, Path], read_timeout_seconds: float = READ_TIMEOUT_SECONDS) -> Self:
        by_name = {path.stem: path for path in programs.values()}
        return cls(by_name["ffmpeg"], by_name["ffprobe"], read_timeout_seconds)

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> Self:
        return cls.from_programs(require_tool(ffmpeg_tool(), data_dir))

    def properties(self, video: Path) -> VideoProperties:
        check_file(video)
        command = [str(self._ffprobe), "-v", "error", "-show_streams", "-show_format", "-of", "json"]
        output = self._run([*command, *input_arguments(video)], video.name)
        try:
            document = json.loads(output)
        except json.JSONDecodeError as error:
            raise VideoError(f"{video.name} could not be read") from error
        return properties_from_probe(document)

    def frames(self, video: Path, size: tuple[int, int] | None = None) -> Iterator[Frame]:
        properties = self.properties(video)
        width, height = size or (properties.width, properties.height)
        command = [str(self._ffmpeg), "-nostdin", "-hide_banner", "-loglevel", "error", "-xerror"]
        output = ["-map", "0:v:0", "-vf", f"scale={width}:{height}", "-fps_mode", "passthrough"]
        raw = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        limit = int(MAX_DURATION_SECONDS * MAX_FRAMES_PER_SECOND)
        with tempfile.TemporaryFile() as errors:
            process = subprocess.Popen(
                [*command, *input_arguments(video), *output, *raw], stdout=subprocess.PIPE, stderr=errors
            )
            expired = threading.Event()
            try:
                yield from self._read(process, width, height, limit, video.name, expired)
                process.wait(timeout=PROBE_TIMEOUT_SECONDS)
                if expired.is_set():
                    raise VideoError(f"reading {video.name} took too long, so it was stopped")
                if process.returncode != 0:
                    raise VideoError(f"{video.name} could not be decoded")
            finally:
                process.kill()
                process.wait()
                if process.stdout is not None:
                    process.stdout.close()

    def _read(
        self,
        process: subprocess.Popen[bytes],
        width: int,
        height: int,
        limit: int,
        name: str,
        expired: threading.Event,
    ) -> Iterator[Frame]:
        size = width * height * CHANNELS
        remaining_seconds = self._read_timeout_seconds
        for count in range(limit + 1):
            started = time.perf_counter()
            data = self._read_within(process, size, remaining_seconds, expired)
            remaining_seconds -= time.perf_counter() - started
            if len(data) < size:
                return
            if count == limit:
                raise VideoError(f"{name} has more frames than the limit of {limit}")
            yield np.frombuffer(data, dtype=np.uint8).reshape(height, width, CHANNELS)

    def _read_within(
        self, process: subprocess.Popen[bytes], size: int, seconds: float, expired: threading.Event
    ) -> bytes:
        if process.stdout is None:
            raise VideoError("the decoder has no output stream")
        if seconds <= 0:
            self._expire(process, expired)
            return b""
        watchdog = threading.Timer(seconds, self._expire, (process, expired))
        watchdog.start()
        try:
            return process.stdout.read(size)
        finally:
            watchdog.cancel()

    @staticmethod
    def _expire(process: subprocess.Popen[bytes], expired: threading.Event) -> None:
        expired.set()
        process.kill()

    @staticmethod
    def _run(command: list[str], what: str) -> str:
        try:
            completed = subprocess.run(command, capture_output=True, check=True, timeout=PROBE_TIMEOUT_SECONDS)
        except (subprocess.SubprocessError, OSError) as error:
            raise VideoError(f"{what} could not be read") from error
        return completed.stdout.decode("utf-8", errors="replace")
