from collections.abc import Iterator
from pathlib import Path

from argos.vision.adapters.ffmpeg_reader import FfmpegReader
from argos.vision.domain.video import Frame, VideoInfo


class FfmpegFrameSource:
    def __init__(self, reader: FfmpegReader, video: Path, camera_id: str, display_path: str) -> None:
        self._reader = reader
        self._video = video
        self._camera_id = camera_id
        self._display_path = display_path

    def info(self) -> VideoInfo:
        properties = self._reader.properties(self._video)
        return VideoInfo(
            self._camera_id,
            self._display_path,
            properties.frames_per_second,
            properties.width,
            properties.height,
            properties.duration_seconds,
        )

    def frames(self) -> Iterator[Frame]:
        return self._reader.frames(self._video)
