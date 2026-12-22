from collections.abc import Sequence

from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.passage_quality import PassageTrace
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth
from argos.evaluation.domain.validation.tracking_metrics import TrackingFrame
from argos.evaluation.validation.recording import Recording
from argos.vision.domain.detection import TrackedDetection
from argos.vision.domain.features import BoundingBox
from argos.vision.domain.limits import Limits
from argos.vision.domain.ports import Tracker
from argos.vision.domain.recorded import above_threshold
from argos.vision.domain.tracks import Track, TrackBook, is_passage

TrackedFrames = list[tuple[TrackedDetection, ...]]
PIPELINE_THRESHOLD = 0.5


def to_box(box: BoundingBox) -> Box:
    return Box(box.left, box.top, box.width, box.height)


def track_recording(recording: Recording, tracker: Tracker, threshold: float = PIPELINE_THRESHOLD) -> TrackedFrames:
    tracker.reset()
    return [tuple(tracker.update(above_threshold(detections, threshold))) for detections in recording.frames]


def tracking_frames(truth: ScenarioTruth, tracked: TrackedFrames) -> list[TrackingFrame]:
    return [
        TrackingFrame(
            truths=truth.frames[index].counted,
            ignored=truth.frames[index].ignored,
            tracks={str(found.track_id): to_box(found.detection.box) for found in detections},
        )
        for index, detections in enumerate(tracked)
    ]


def form_tracks(tracked: TrackedFrames, limits: Limits, frames_per_second: float) -> list[Track]:
    book = TrackBook(limits)
    formed: list[Track] = []
    for frame_index, detections in enumerate(tracked):
        time_seconds = frame_index / frames_per_second
        for found in detections:
            book.add(found, frame_index, time_seconds)
        formed += book.close_stale(time_seconds)
    formed += book.close_all()
    return [track for track in formed if is_passage(track, limits)]


def trace_of(track: Track, camera_id: str) -> PassageTrace:
    return PassageTrace(
        f"{camera_id}-{track.track_id}-{track.first_frame_index}",
        {tracked.frame_index: to_box(tracked.box) for tracked in track.boxes},
    )


def passage_traces(tracks: Sequence[Track], camera_id: str) -> list[PassageTrace]:
    return [trace_of(track, camera_id) for track in tracks]
