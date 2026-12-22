from dataclasses import dataclass
from enum import StrEnum

from argos.matching.domain.query import RequestedFeatures
from argos.vision import Feature, FeatureValue, NotObservedReason, Passage, VehicleType

TYPES_NOT_SEPARATED_YET = frozenset({VehicleType.VAN, VehicleType.UTILITY})


class Outcome(StrEnum):
    MATCHED = "matched"
    MISMATCHED = "mismatched"
    NOT_OBSERVED = "not_observed"


@dataclass(frozen=True, slots=True)
class Comparison:
    feature: Feature
    outcome: Outcome
    confidence: float | None = None
    not_observed_reason: NotObservedReason | None = None
    observed_value: FeatureValue | None = None


def compare(requested: RequestedFeatures, passage: Passage) -> tuple[Comparison, ...]:
    wanted: list[tuple[Feature, FeatureValue | None]] = [
        (Feature.VEHICLE_TYPE, requested.vehicle_type),
        (Feature.BODY_STYLE, requested.body_style),
        (Feature.COLOR, requested.color),
        (Feature.CARGO, requested.roof_cargo),
    ]
    comparisons = [compare_value(feature, value, passage) for feature, value in wanted if value is not None]
    unsupported = set(requested.unsupported)
    if requested.license_plate is not None:
        unsupported.add(Feature.LICENSE_PLATE)
    comparisons += [not_supported(feature) for feature in Feature if feature in unsupported]
    return tuple(comparisons)


def compare_value(feature: Feature, wanted: FeatureValue, passage: Passage) -> Comparison:
    if wanted in TYPES_NOT_SEPARATED_YET:
        return not_supported(feature)
    if feature == Feature.BODY_STYLE:
        other_type = type_without_body_style(passage)
        if other_type is not None:
            return other_type
    observed = passage.feature(feature)
    if observed is None:
        return Comparison(feature, Outcome.NOT_OBSERVED, not_observed_reason=NotObservedReason.LOW_CONFIDENCE)
    if observed.value is None:
        return Comparison(feature, Outcome.NOT_OBSERVED, not_observed_reason=observed.not_observed_reason)
    outcome = Outcome.MATCHED if observed.value == wanted else Outcome.MISMATCHED
    return Comparison(feature, outcome, observed.confidence, observed_value=observed.value)


def type_without_body_style(passage: Passage) -> Comparison | None:
    observed = passage.feature(Feature.VEHICLE_TYPE)
    if observed is None or observed.value is None or observed.value == VehicleType.CAR:
        return None
    return Comparison(Feature.BODY_STYLE, Outcome.MISMATCHED, observed.confidence, observed_value=observed.value)


def not_supported(feature: Feature) -> Comparison:
    return Comparison(feature, Outcome.NOT_OBSERVED, not_observed_reason=NotObservedReason.NOT_SUPPORTED_YET)
