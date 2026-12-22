from collections.abc import Sequence

from argos.evaluation.domain.validation.characteristic_scores import Reading, Value
from argos.evaluation.domain.validation.passage_quality import PassageMatch
from argos.evaluation.domain.validation.scenario_truth import ScenarioTruth, VehicleTruth
from argos.evaluation.validation.observation import ObservedPassage
from argos.vision.domain.features import Feature, ObservedFeature
from argos.vision.domain.observation import Observation

TYPE = "type"
BODY_STYLE = "body_style"
COLOR = "color"
CARGO = "cargo"
CAR = "car"
LARGE = "large"
VAN = "van"
FEATURES = {
    TYPE: Feature.VEHICLE_TYPE,
    BODY_STYLE: Feature.BODY_STYLE,
    COLOR: Feature.COLOR,
    CARGO: Feature.CARGO,
}


def readings_of(
    truth: ScenarioTruth, matches: Sequence[PassageMatch], passages: Sequence[ObservedPassage]
) -> list[Reading]:
    readings: list[Reading] = []
    for match, passage in zip(matches, passages, strict=True):
        if match.identity is None:
            continue
        vehicle = truth.vehicles[match.identity]
        groups = (truth.weather, CAR if vehicle.vehicle_type == CAR else LARGE)
        readings += [
            _reading(passage.observation, name, expected, groups) for name, expected in _expected(vehicle).items()
        ]
    return readings


def van_types(
    truth: ScenarioTruth, matches: Sequence[PassageMatch], passages: Sequence[ObservedPassage]
) -> list[Value | None]:
    return [
        _observed_value(_feature_of(passage.observation, TYPE))
        for match, passage in zip(matches, passages, strict=True)
        if match.identity is not None and truth.vehicles[match.identity].vehicle_type == VAN
    ]


def _expected(vehicle: VehicleTruth) -> dict[str, Value]:
    expected: dict[str, Value] = {CARGO: vehicle.cargo}
    if vehicle.vehicle_type != VAN:
        expected[TYPE] = vehicle.vehicle_type
    if vehicle.vehicle_type == CAR and vehicle.body_style is not None:
        expected[BODY_STYLE] = vehicle.body_style
    if vehicle.color is not None:
        expected[COLOR] = vehicle.color
    return expected


def _reading(observation: Observation, name: str, expected: Value, groups: tuple[str, ...]) -> Reading:
    feature = _feature_of(observation, name)
    confidence = feature.confidence if feature is not None else None
    return Reading(name, expected, _observed_value(feature), groups, confidence)


def _feature_of(observation: Observation, name: str) -> ObservedFeature | None:
    return next((feature for feature in observation.features if feature.feature == FEATURES[name]), None)


def _observed_value(feature: ObservedFeature | None) -> Value | None:
    if feature is None or feature.value is None:
        return None
    return feature.value if isinstance(feature.value, bool) else str(feature.value)
