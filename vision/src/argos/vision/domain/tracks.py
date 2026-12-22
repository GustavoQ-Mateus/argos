from dataclasses import dataclass, field

from argos.vision.domain.crops import CropSelector
from argos.vision.domain.detection import TrackedDetection
from argos.vision.domain.features import ObservedFeature, VehicleType
from argos.vision.domain.limits import Limits
from argos.vision.domain.passage import Passage, TrackedBox


@dataclass(slots=True)
class Track:
    track_id: int
    first_frame_index: int
    selector: CropSelector
    boxes: list[TrackedBox] = field(default_factory=list[TrackedBox])
    vehicle_types: list[VehicleType] = field(default_factory=list[VehicleType])

    @property
    def frame_count(self) -> int:
        return len(self.boxes)

    @property
    def last_seen_seconds(self) -> float:
        return self.boxes[-1].time_seconds


class TrackBook:
    def __init__(self, limits: Limits) -> None:
        self._limits = limits
        self._open: dict[int, Track] = {}

    def add(self, tracked: TrackedDetection, frame_index: int, time_seconds: float) -> Track:
        track = self._open.get(tracked.track_id)
        if track is None:
            track = Track(tracked.track_id, frame_index, CropSelector(self._limits))
            self._open[tracked.track_id] = track
        detection = tracked.detection
        track.boxes.append(TrackedBox(frame_index, time_seconds, detection.box, detection.confidence))
        track.vehicle_types.append(detection.vehicle_type)
        return track

    def close_stale(self, time_seconds: float) -> list[Track]:
        delay = self._limits.track_close_delay_seconds
        stale = [track for track in self._open.values() if time_seconds - track.last_seen_seconds > delay]
        return self._close(stale)

    def close_all(self) -> list[Track]:
        return self._close(list(self._open.values()))

    def _close(self, tracks: list[Track]) -> list[Track]:
        for track in tracks:
            del self._open[track.track_id]
        return sorted(tracks, key=lambda track: track.track_id)


def is_passage(track: Track, limits: Limits) -> bool:
    return track.frame_count >= limits.min_track_frames


def form_passage(camera_id: str, track: Track, features: tuple[ObservedFeature, ...]) -> Passage:
    return Passage(
        passage_id=f"{camera_id}-{track.track_id}-{track.first_frame_index}",
        camera_id=camera_id,
        track_id=str(track.track_id),
        start_seconds=track.boxes[0].time_seconds,
        end_seconds=track.last_seen_seconds,
        boxes=tuple(track.boxes),
        features=features,
    )
