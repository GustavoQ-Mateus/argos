import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field

from argos.vision.domain.detection import Detection
from argos.vision.domain.limits import Limits
from argos.vision.domain.observation import observe_track
from argos.vision.domain.ports import Detector, FeatureObserver, FrameSource, Tracker
from argos.vision.domain.records import (
    IndexedPassage,
    IndexedVideo,
    ProcessResult,
    StageSeconds,
)
from argos.vision.domain.tracks import Track, TrackBook, form_passage, is_passage
from argos.vision.domain.video import Frame

FRAME_BATCH_SIZE = 8

Clock = Callable[[], float]


@dataclass(slots=True)
class Stopwatch:
    clock: Clock
    read: float = 0.0
    detect: float = 0.0
    track: float = 0.0
    crops: float = 0.0
    observe: float = 0.0
    _marks: dict[str, float] = field(default_factory=dict[str, float])

    def start(self, stage: str) -> None:
        self._marks[stage] = self.clock()

    def stop(self, stage: str) -> None:
        setattr(self, stage, getattr(self, stage) + self.clock() - self._marks[stage])

    def seconds(self) -> StageSeconds:
        return StageSeconds(self.read, self.detect, self.track, self.crops, self.observe)


def process_video(
    source: FrameSource,
    detector: Detector,
    tracker: Tracker,
    observer: FeatureObserver,
    limits: Limits,
    clock: Clock = time.perf_counter,
) -> ProcessResult:
    info = source.info()
    tracker.reset()
    book = TrackBook(limits)
    watch = Stopwatch(clock)
    indexed: list[IndexedPassage] = []
    frame_index = 0
    for batch in batches(source.frames(), watch):
        watch.start("detect")
        detections = detector.detect(batch)
        watch.stop("detect")
        for frame, found in zip(batch, detections, strict=True):
            time_seconds = frame_index / info.frames_per_second
            closed = follow(frame, found, frame_index, time_seconds, tracker, book, watch)
            indexed += observed_passages(closed, info.camera_id, observer, limits, watch)
            frame_index += 1
    indexed += observed_passages(book.close_all(), info.camera_id, observer, limits, watch)
    models = (detector.version, tracker.version, observer.version)
    return ProcessResult(IndexedVideo(info, models, tuple(indexed)), frame_index, watch.seconds())


def batches(frames: Iterator[Frame], watch: Stopwatch) -> Iterator[list[Frame]]:
    while True:
        watch.start("read")
        batch = [frame for _, frame in zip(range(FRAME_BATCH_SIZE), frames, strict=False)]
        watch.stop("read")
        if not batch:
            return
        yield batch


def follow(
    frame: Frame,
    found: Sequence[Detection],
    frame_index: int,
    time_seconds: float,
    tracker: Tracker,
    book: TrackBook,
    watch: Stopwatch,
) -> list[Track]:
    watch.start("track")
    tracked = tracker.update(found)
    watch.stop("track")
    watch.start("crops")
    for detection in tracked:
        track = book.add(detection, frame_index, time_seconds)
        track.selector.consider(frame, detection.detection.box, frame_index, time_seconds)
    closed = book.close_stale(time_seconds)
    watch.stop("crops")
    return closed


def observed_passages(
    tracks: list[Track], camera_id: str, observer: FeatureObserver, limits: Limits, watch: Stopwatch
) -> list[IndexedPassage]:
    passages: list[IndexedPassage] = []
    watch.start("observe")
    for track in tracks:
        if not is_passage(track, limits):
            continue
        observation = observe_track(track, observer, limits)
        passage = form_passage(camera_id, track, observation.features)
        passages.append(IndexedPassage(passage, observation.embeddings))
    watch.stop("observe")
    return passages
