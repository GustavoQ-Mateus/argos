import subprocess
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import IO

from argos.evaluation.probe.ports import BuildInfo

FRAME_WIDTH = 1920
FRAME_HEIGHT = 1080
FRAMES_PER_SECOND = 10
ENCODER_FLAGS = ("-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-row-mt", "1", "-b:v", "2M")
QUERY_TIMEOUT_SECONDS = 60.0
FINISH_TIMEOUT_SECONDS = 600.0


class FfmpegSink:
    def __init__(self, executable: Path, cameras: int, folder: Path) -> None:
        self._folder = folder
        self._blocked = 0.0
        self._processes = [self._start(executable, folder / f"camera-{camera}.webm") for camera in range(cameras)]

    @property
    def blocked_seconds(self) -> float:
        return self._blocked

    def write(self, camera: int, frame: bytes) -> None:
        stream = self._stream(camera)
        started = time.perf_counter()
        stream.write(frame)
        self._blocked += time.perf_counter() - started

    def finish(self) -> None:
        started = time.perf_counter()
        for process in self._processes:
            if process.stdin is not None:
                process.stdin.close()
        for process in self._processes:
            process.wait(timeout=FINISH_TIMEOUT_SECONDS)
        self._blocked += time.perf_counter() - started

    def output_sizes(self) -> Mapping[str, int]:
        return {path.name: path.stat().st_size for path in sorted(self._folder.glob("*.webm"))}

    def _stream(self, camera: int) -> IO[bytes]:
        stream = self._processes[camera].stdin
        if stream is None:
            raise RuntimeError("the encoder has no input stream")
        return stream

    @staticmethod
    def _start(executable: Path, destination: Path) -> subprocess.Popen[bytes]:
        command = [
            str(executable),
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgra",
            "-s",
            f"{FRAME_WIDTH}x{FRAME_HEIGHT}",
            "-r",
            str(FRAMES_PER_SECOND),
            "-i",
            "-",
            *ENCODER_FLAGS,
            "-pix_fmt",
            "yuv420p",
            str(destination),
        ]
        return subprocess.Popen(command, stdin=subprocess.PIPE)


class FfmpegVideo:
    def __init__(self, executable: Path) -> None:
        self._executable = executable

    def build_info(self) -> BuildInfo:
        return BuildInfo(self._query("-version"), self._query("-encoders"), self._flags())

    def open_sink(self, cameras: int, folder: Path) -> FfmpegSink:
        return FfmpegSink(self._executable, cameras, folder)

    def _query(self, option: str) -> str:
        completed = subprocess.run(
            [str(self._executable), "-hide_banner", option],
            capture_output=True,
            text=True,
            check=True,
            timeout=QUERY_TIMEOUT_SECONDS,
        )
        return completed.stdout

    @staticmethod
    def _flags() -> Sequence[str]:
        return ENCODER_FLAGS
