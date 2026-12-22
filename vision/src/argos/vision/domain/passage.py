from dataclasses import dataclass

from argos.vision.domain.features import BoundingBox, Feature, ObservedFeature


@dataclass(frozen=True, slots=True)
class TrackedBox:
    frame_index: int
    time_seconds: float
    box: BoundingBox
    confidence: float


@dataclass(frozen=True, slots=True)
class Passage:
    passage_id: str
    camera_id: str
    track_id: str
    start_seconds: float
    end_seconds: float
    boxes: tuple[TrackedBox, ...]
    features: tuple[ObservedFeature, ...]

    def __post_init__(self) -> None:
        if self.end_seconds < self.start_seconds:
            raise ValueError("a passage cannot end before it starts")
        names = [feature.feature for feature in self.features]
        if len(names) != len(set(names)):
            raise ValueError("a passage observes a feature twice")

    def feature(self, feature: Feature) -> ObservedFeature | None:
        return next((observed for observed in self.features if observed.feature == feature), None)
