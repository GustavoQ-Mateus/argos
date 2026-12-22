from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from argos.evaluation.assessment.measures import ScenarioMeasurement, identities_of, measure
from argos.evaluation.assessment.search_hits import MethodRanks
from argos.evaluation.domain.validation.box import Box
from argos.evaluation.domain.validation.scenario_truth import FrameTruth, ScenarioTruth, VehicleTruth
from argos.evaluation.domain.validation.tracking_metrics import TrackingCounts
from argos.vision import (
    BodyStyle,
    BoundingBox,
    Color,
    Feature,
    FeatureValue,
    IndexedPassage,
    NotObservedReason,
    ObservedFeature,
    Passage,
    TrackedBox,
    VehicleType,
)

FRAMES = 3
TARGET_BOX = Box(100, 100, 200, 100)
OTHER_BOX = Box(600, 100, 200, 100)
SMALL_BOX = Box(900, 100, 30, 20)


def vehicle(identity: str, **changes: Any) -> VehicleTruth:
    values: dict[str, Any] = {
        "identity": identity,
        "vehicle_type": "car",
        "body_style": "suv",
        "color": "gray",
        "cargo": True,
        "large": False,
        "role": "target",
    }
    values.update(changes)
    return VehicleTruth(**values)


def truth(name: str = "eval01", weather: str = "sunny") -> ScenarioTruth:
    frames = tuple(FrameTruth({"target": TARGET_BOX, "other": OTHER_BOX}, (SMALL_BOX,)) for _ in range(FRAMES))
    vehicles = {
        "target": vehicle("target"),
        "other": vehicle("other", body_style="sedan", color="white", cargo=False, role="filler"),
    }
    return ScenarioTruth(name, weather, 10, 1920, 1080, vehicles, frames)


def passage(name: str, box: Box, *features: ObservedFeature) -> IndexedPassage:
    boxes = tuple(
        TrackedBox(index, index / 10, BoundingBox(box.left, box.top, box.width, box.height), 0.9)
        for index in range(FRAMES)
    )
    return IndexedPassage(Passage(name, "cam0", name, 0.0, 0.3, boxes, features), np.ones((1, 2), dtype=np.float32))


def observed(feature: Feature, value: FeatureValue, confidence: float = 0.9) -> ObservedFeature:
    return ObservedFeature.observed(feature, value, confidence)


def lost(feature: Feature) -> ObservedFeature:
    return ObservedFeature.not_observed(feature, NotObservedReason.LOW_CONFIDENCE)


def perfect_target() -> IndexedPassage:
    return passage(
        "p-target",
        TARGET_BOX,
        observed(Feature.VEHICLE_TYPE, VehicleType.CAR),
        observed(Feature.BODY_STYLE, BodyStyle.SUV),
        observed(Feature.COLOR, Color.GRAY),
        observed(Feature.CARGO, True),
    )


def poor_other() -> IndexedPassage:
    return passage(
        "p-other",
        OTHER_BOX,
        observed(Feature.VEHICLE_TYPE, VehicleType.CAR),
        observed(Feature.BODY_STYLE, BodyStyle.SEDAN),
        observed(Feature.COLOR, Color.GRAY),
        lost(Feature.CARGO),
    )


def counts(switches: int = 2, fragmentations: int = 1) -> TrackingCounts:
    return TrackingCounts((8,), (2,), (0,), (7.0,), switches, fragmentations)


def ranks(first: int | None, features: int | None = None, text: int | None = None) -> MethodRanks:
    return MethodRanks(first, features, text)


def scenario(
    name: str = "eval01", weather: str = "sunny", ranks_by_language: dict[str, MethodRanks] | None = None
) -> ScenarioMeasurement:
    languages = {"pt-BR": ranks(1), "en": ranks(1)} | (ranks_by_language or {})
    return ScenarioMeasurement(truth(name, weather), (perfect_target(), poor_other()), languages)


def test_the_accuracy_and_the_rate_of_not_observed_of_each_feature_come_from_the_readings_of_identified_passages() -> (
    None
):
    measures = measure([scenario()], 0.93, counts())

    assert measures.features["color"].accuracy == pytest.approx(0.5)
    assert measures.features["body_style"].accuracy == 1.0
    assert measures.features["type"].accuracy == 1.0
    assert measures.features["cargo"].accuracy == 1.0
    assert measures.features["cargo"].not_observed_rate == pytest.approx(0.5)
    assert measures.features["color"].not_observed_rate == 0.0


def test_the_detection_and_the_tracking_numbers_are_the_ones_given() -> None:
    measures = measure([scenario()], 0.93, counts(switches=4, fragmentations=3))

    assert measures.detection_ap50 == 0.93
    assert measures.identity_switches == 4
    assert measures.fragmentations == 3
    assert 0.0 < measures.hota <= 1.0


def test_the_passages_are_judged_with_the_identities_of_the_ground_truth() -> None:
    measures = measure([scenario()], 0.9, counts())

    assert measures.passages_with_identity == 2
    assert measures.passages_without_identity == 0
    assert measures.bad_passage_rate == 0.0


def test_a_second_passage_of_the_same_vehicle_makes_both_broken() -> None:
    twice = ScenarioMeasurement(
        truth(), (perfect_target(), passage("p-again", TARGET_BOX), poor_other()), {"en": ranks(1)}
    )

    assert measure([twice], 0.9, counts()).bad_passage_rate == pytest.approx(2 / 3)


def in_scenario(name: str, *entries: IndexedPassage) -> tuple[IndexedPassage, ...]:
    return tuple(
        replace(entry, passage=replace(entry.passage, passage_id=f"{name}-{entry.passage.passage_id}"))
        for entry in entries
    )


def test_vehicles_with_the_same_names_in_different_scenarios_do_not_make_the_passages_broken() -> None:
    scenarios = [
        ScenarioMeasurement(truth(name), in_scenario(name, perfect_target(), poor_other()), {"en": ranks(1)})
        for name in ("eval01", "eval02")
    ]

    measures = measure(scenarios, 0.9, counts())

    assert measures.passages_with_identity == 4
    assert measures.bad_passage_rate == 0.0


def test_a_broken_passage_in_one_scenario_is_still_counted_when_the_scenarios_are_summed() -> None:
    clean = ScenarioMeasurement(
        truth("eval01"), in_scenario("eval01", perfect_target(), poor_other()), {"en": ranks(1)}
    )
    broken = ScenarioMeasurement(
        truth("eval02"),
        in_scenario("eval02", perfect_target(), passage("p-again", TARGET_BOX), poor_other()),
        {"en": ranks(1)},
    )

    measures = measure([clean, broken], 0.9, counts())

    assert measures.passages_with_identity == 5
    assert measures.bad_passage_rate == pytest.approx(2 / 5)


def test_the_search_counts_first_and_top_five_per_language_and_per_method() -> None:
    scenarios = [
        scenario("eval01", ranks_by_language={"pt-BR": ranks(1, 2, 3), "en": ranks(2, 1, None)}),
        scenario("eval02", ranks_by_language={"pt-BR": ranks(5, 1, 1), "en": ranks(None, None, 5)}),
    ]

    search = measure(scenarios, 0.9, counts()).search

    assert (search["pt-BR"]["search"].first, search["pt-BR"]["search"].top_five) == (1, 2)
    assert (search["pt-BR"]["features_only"].first, search["pt-BR"]["features_only"].top_five) == (1, 2)
    assert (search["pt-BR"]["text_only"].first, search["pt-BR"]["text_only"].top_five) == (1, 2)
    assert (search["en"]["search"].first, search["en"]["search"].top_five) == (0, 1)
    assert (search["en"]["features_only"].first, search["en"]["text_only"].top_five) == (1, 1)
    assert search["en"]["search"].scenarios == 2


def test_the_accuracy_is_also_given_by_weather_and_by_light() -> None:
    scenarios = [scenario("eval01", "sunny"), scenario("eval02", "night"), scenario("eval03", "rainy")]

    groups = measure(scenarios, 0.9, counts()).groups

    assert set(groups) >= {"sunny", "night", "rainy", "day", "car"}
    assert groups["night"]["color"].accuracy == pytest.approx(0.5)
    assert groups["day"]["cargo"].not_observed_rate == pytest.approx(0.5)


def test_the_vehicles_too_small_to_count_are_reported_apart() -> None:
    measures = measure([scenario(), scenario("eval02")], 0.9, counts())

    assert measures.small_boxes == 2 * FRAMES
    assert measures.counted_vehicles == 4


def test_the_vans_are_reported_apart_by_what_they_were_read_as() -> None:
    van_truth = ScenarioTruth(
        "eval01",
        "sunny",
        10,
        1920,
        1080,
        {"target": vehicle("target", vehicle_type="van", body_style=None), "other": vehicle("other", role="filler")},
        tuple(FrameTruth({"target": TARGET_BOX, "other": OTHER_BOX}, ()) for _ in range(FRAMES)),
    )
    van_passage = passage(
        "p-van", TARGET_BOX, observed(Feature.VEHICLE_TYPE, VehicleType.TRUCK), lost(Feature.BODY_STYLE)
    )
    measured = ScenarioMeasurement(van_truth, (van_passage, poor_other()), {"en": ranks(1)})

    vans = measure([measured], 0.9, counts()).vans

    assert vans == {"truck": 1}


def test_the_identity_of_each_passage_is_the_vehicle_of_the_ground_truth_it_follows() -> None:
    identities = identities_of(truth(), (perfect_target(), poor_other()))

    assert identities == {"p-target": "target", "p-other": "other"}
