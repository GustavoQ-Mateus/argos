from collections import Counter
from dataclasses import dataclass

import numpy as np

from argos.vision.domain.crops import Crop
from argos.vision.domain.features import (
    BodyStyle,
    Color,
    Feature,
    FeatureValue,
    NotObservedReason,
    ObservedFeature,
    VehicleType,
)
from argos.vision.domain.limits import Limits
from argos.vision.domain.ports import FeatureObserver
from argos.vision.domain.records import Embeddings
from argos.vision.domain.tracks import Track

OBSERVED_GROUPS: dict[Feature, tuple[FeatureValue, ...]] = {
    Feature.BODY_STYLE: tuple(BodyStyle),
    Feature.COLOR: tuple(Color),
    Feature.CARGO: (True, False),
}
FEATURES_FROM_THE_IMAGE = tuple(OBSERVED_GROUPS)
NOT_SUPPORTED_YET = tuple(
    feature for feature in Feature if feature != Feature.VEHICLE_TYPE and feature not in OBSERVED_GROUPS
)


@dataclass(frozen=True, slots=True, eq=False)
class Observation:
    features: tuple[ObservedFeature, ...]
    embeddings: Embeddings


def observe_track(track: Track, observer: FeatureObserver, limits: Limits) -> Observation:
    crops = track.selector.crops()
    features = [observe_vehicle_type(track, limits)]
    reason = track.selector.missing_reason()
    if reason is not None:
        features += [ObservedFeature.not_observed(feature, reason) for feature in FEATURES_FROM_THE_IMAGE]
        return Observation(with_unsupported(features), np.empty((0, 0), dtype=np.float32))
    return observe_crops(crops, features, observer, limits)


def observe_crops(
    crops: tuple[Crop, ...], features: list[ObservedFeature], observer: FeatureObserver, limits: Limits
) -> Observation:
    readings = observer.observe([crop.pixels for crop in crops])
    thresholds = {
        Feature.BODY_STYLE: limits.body_style_confidence,
        Feature.COLOR: limits.color_confidence,
        Feature.CARGO: limits.cargo_confidence,
    }
    for feature, values in OBSERVED_GROUPS.items():
        average = readings.probabilities[feature].mean(axis=0)
        best = int(average.argmax())
        confidence = float(average[best])
        if confidence < thresholds[feature]:
            features.append(ObservedFeature.not_observed(feature, NotObservedReason.LOW_CONFIDENCE))
        else:
            features.append(ObservedFeature.observed(feature, values[best], confidence))
    return Observation(with_unsupported(features), readings.embeddings)


def observe_vehicle_type(track: Track, limits: Limits) -> ObservedFeature:
    counts = Counter(track.vehicle_types)
    vehicle_type = max(counts, key=lambda candidate: (counts[candidate], candidate_confidence(track, candidate)))
    confidence = candidate_confidence(track, vehicle_type)
    if confidence < limits.type_confidence:
        return ObservedFeature.not_observed(Feature.VEHICLE_TYPE, NotObservedReason.LOW_CONFIDENCE)
    return ObservedFeature.observed(Feature.VEHICLE_TYPE, vehicle_type, confidence)


def candidate_confidence(track: Track, vehicle_type: VehicleType) -> float:
    confidences = [
        tracked.confidence
        for tracked, seen_type in zip(track.boxes, track.vehicle_types, strict=True)
        if seen_type == vehicle_type
    ]
    return sum(confidences) / len(confidences)


def with_unsupported(features: list[ObservedFeature]) -> tuple[ObservedFeature, ...]:
    unsupported = [
        ObservedFeature.not_observed(feature, NotObservedReason.NOT_SUPPORTED_YET) for feature in NOT_SUPPORTED_YET
    ]
    return (*features, *unsupported)
