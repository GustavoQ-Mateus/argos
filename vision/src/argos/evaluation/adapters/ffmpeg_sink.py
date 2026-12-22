import subprocess
from pathlib import Path

ENCODER = "libvpx-vp9"
LIST_TIMEOUT_SECONDS = 60.0
QUALITY_FLAGS = (
    "-c:v",
    ENCODER,
    "-crf",
    "31",
    "-b:v",
    "0",
    "-deadline",
    "good",
    "-cpu-used",
    "2",
    "-row-mt",
    "1",
    "-tile-columns",
    "2",
    "-pix_fmt",
    "yuv420p",
)
SECONDS_BETWEEN_KEY_FRAMES = 2
FINISH_TIMEOUT_SECONDS = 1800.0


def require_encoder(executable: Path) -> None:
    command = [str(executable), "-hide_banner", "-encoders"]
    listing = subprocess.run(command, capture_output=True, text=True, check=True, timeout=LIST_TIMEOUT_SECONDS)
    if ENCODER not in listing.stdout.split():
        raise RuntimeError(f"{executable} has no {ENCODER} encoder")


class VideoSink:
    def __init__(self, executable: Path, destination: Path, width: int, height: int, frames_per_second: int) -> None:
        command = [str(executable), "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
        source = ["-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{width}x{height}", "-r", str(frames_per_second)]
        key_frames = ["-g", str(frames_per_second * SECONDS_BETWEEN_KEY_FRAMES)]
        self._process = subprocess.Popen(
            [*command, *source, "-i", "-", *QUALITY_FLAGS, *key_frames, str(destination)], stdin=subprocess.PIPE
        )

    def write(self, bgra: bytes) -> None:
        if self._process.stdin is None:
            raise RuntimeError("the encoder has no input stream")
        self._process.stdin.write(bgra)

    def finish(self) -> None:
        if self._process.stdin is not None:
            self._process.stdin.close()
        code = self._process.wait(timeout=FINISH_TIMEOUT_SECONDS)
        if code != 0:
            raise RuntimeError(f"the encoder ended with code {code}")
