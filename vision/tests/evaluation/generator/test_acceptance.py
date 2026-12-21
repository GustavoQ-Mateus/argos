import pytest

from argos.evaluation.domain.acceptance import check_scenario, is_countable
from argos.evaluation.domain.ground_truth import CargoFit, VehicleAnnotation
from argos.evaluation.domain.planner import PlannedVehicle, Role, ScenarioPlan, plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather
from argos.evaluation.domain.traffic import TrafficFailures
from argos.vision import BoundingBox

MEASURED = ScenarioDefinition("val01", Usage.VALIDATION, 5, Weather.SUNNY, 60, 10)
SHOWCASE = ScenarioDefinition("showcase01", Usage.SHOWCASE, 5, Weather.SUNNY, 40, 30)
FRAME_WIDTH = 1920


def seen(identity: str, width: int = 100, share: float = 0.9, cargo: int = 0) -> VehicleAnnotation:
    return VehicleAnnotation(identity, BoundingBox(10, 10, width, 60), 4000, share, cargo, share)


def good_frames(plan: ScenarioPlan, width: int = 100, frames: int = 20) -> list[list[VehicleAnnotation]]:
    everyone = [seen(vehicle.identity, width, cargo=200 if vehicle.cargo else 0) for vehicle in plan.vehicles]
    return [everyone for _ in range(frames)]


def resting(plan: ScenarioPlan, inside: int = 200, gap: float = 0.03, shown: float = 1.0) -> list[CargoFit]:
    return [CargoFit(vehicle.identity, 200, inside, gap, shown) for vehicle in plan.vehicles if vehicle.cargo]


def vehicle_of(plan: ScenarioPlan, role: Role) -> PlannedVehicle:
    return next(vehicle for vehicle in plan.vehicles if vehicle.role == role)


def without(frames: list[list[VehicleAnnotation]], identity: str) -> list[list[VehicleAnnotation]]:
    return [[item for item in frame if item.identity != identity] for frame in frames]


def test_small_or_mostly_hidden_vehicles_do_not_count() -> None:
    assert is_countable(seen("a", width=64, share=0.5))
    assert not is_countable(seen("a", width=63))
    assert not is_countable(seen("a", share=0.49))


def test_a_scenario_where_everyone_is_seen_has_no_problem() -> None:
    plan = plan_scenario(MEASURED)

    assert check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH, cargo_fits=resting(plan)) == []


def test_missing_frames_are_reported() -> None:
    plan = plan_scenario(MEASURED)

    problems = check_scenario(plan, good_frames(plan, frames=599), FRAME_WIDTH, cargo_fits=resting(plan))

    assert problems == ["the recording has 599 frames, not 600"]


def test_a_key_vehicle_that_never_shows_up_is_reported() -> None:
    plan = plan_scenario(MEASURED)
    lookalike = vehicle_of(plan, Role.SAME_MODEL_AND_COLOR)

    problems = check_scenario(
        plan, without(good_frames(plan, frames=600), lookalike.identity), FRAME_WIDTH, cargo_fits=resting(plan)
    )

    assert problems == [f"{lookalike.identity} ({lookalike.role}) is not clearly seen"]


def test_cargo_that_cannot_be_seen_on_the_roof_is_reported() -> None:
    plan = plan_scenario(MEASURED)
    target = vehicle_of(plan, Role.TARGET)
    frames = [
        [seen(item.identity) if item.identity == target.identity else item for item in frame]
        for frame in good_frames(plan, frames=600)
    ]

    problems = check_scenario(plan, frames, FRAME_WIDTH, cargo_fits=resting(plan))

    assert problems == [f"the cargo of {target.identity} ({target.role}) is not clearly seen"]


def test_fewer_than_twelve_vehicles_in_the_picture_is_reported() -> None:
    plan = plan_scenario(MEASURED)
    fillers = [vehicle.identity for vehicle in plan.vehicles if vehicle.role == Role.FILLER]
    frames = good_frames(plan, frames=600)
    for identity in fillers[:3]:
        frames = without(frames, identity)

    problems = check_scenario(plan, frames, FRAME_WIDTH, cargo_fits=resting(plan))

    assert problems == ["only 11 vehicles are clearly seen, at least 12 are needed"]


def test_in_the_showcase_the_target_has_to_fill_a_quarter_of_the_width() -> None:
    plan = plan_scenario(SHOWCASE)

    small = check_scenario(plan, good_frames(plan, width=479, frames=1200), FRAME_WIDTH, cargo_fits=resting(plan))
    large = check_scenario(plan, good_frames(plan, width=480, frames=1200), FRAME_WIDTH, cargo_fits=resting(plan))

    assert small == ["the target never fills a quarter of the frame width"]
    assert large == []


def loaded_vehicles(plan: ScenarioPlan) -> list[PlannedVehicle]:
    return [vehicle for vehicle in plan.vehicles if vehicle.cargo]


@pytest.mark.parametrize(
    ("inside", "gap", "complaint"),
    [
        (0, 0.49, "does not rest on the roof: its lowest point is 49 cm above it"),
        (100, 0.03, "is not where it should be: only 50% of its pixels fall inside its box"),
    ],
)
def test_cargo_away_from_its_place_on_the_roof_refuses_the_scenario(inside: int, gap: float, complaint: str) -> None:
    plan = plan_scenario(MEASURED)

    problems = check_scenario(
        plan, good_frames(plan, frames=600), FRAME_WIDTH, cargo_fits=resting(plan, inside=inside, gap=gap)
    )

    assert problems == [f"the cargo of {item.identity} ({item.role}) {complaint}" for item in loaded_vehicles(plan)]


def test_cargo_never_found_above_a_roof_cannot_be_accepted() -> None:
    plan = plan_scenario(MEASURED)

    problems = check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH)

    assert problems == [
        f"the cargo of {item.identity} ({item.role}) is never found above the roof" for item in loaded_vehicles(plan)
    ]


def test_frames_with_too_few_cargo_pixels_are_not_judged() -> None:
    plan = plan_scenario(MEASURED)
    glimpses = [CargoFit(item.identity, 10, 0, 0.9, 1.0) for item in loaded_vehicles(plan)]

    assert check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH, cargo_fits=resting(plan) + glimpses) == []


def test_one_frame_showing_the_cargo_touching_the_roof_is_enough_for_the_gap() -> None:
    plan = plan_scenario(MEASURED)
    hidden_base = resting(plan, gap=0.3)

    assert (
        check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH, cargo_fits=resting(plan) + hidden_base) == []
    )


def test_cargo_sunk_into_the_roof_refuses_the_scenario() -> None:
    plan = plan_scenario(MEASURED)

    problems = check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH, cargo_fits=resting(plan, shown=0.4))

    assert problems == [
        f"the cargo of {item.identity} ({item.role}) is sunk into the roof: only 40% of its height shows"
        for item in loaded_vehicles(plan)
    ]


def test_one_frame_showing_the_full_height_of_the_cargo_is_enough() -> None:
    plan = plan_scenario(MEASURED)
    half_hidden = resting(plan, shown=0.4)

    assert (
        check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH, cargo_fits=resting(plan) + half_hidden) == []
    )


def test_vehicles_the_traffic_lost_are_named_before_the_count_they_cause() -> None:
    plan = plan_scenario(MEASURED)
    fillers = [vehicle for vehicle in plan.vehicles if vehicle.role == Role.FILLER]
    stuck, unplaced = fillers[0], fillers[1:4]
    frames = good_frames(plan, frames=600)
    for vehicle in unplaced:
        frames = without(frames, vehicle.identity)
    traffic = TrafficFailures(tuple(vehicle.identity for vehicle in unplaced), (stuck.identity,))

    problems = check_scenario(plan, frames, FRAME_WIDTH, cargo_fits=resting(plan), traffic=traffic)

    assert problems == [
        *[f"{vehicle.identity} (filler) was never placed: its entry stayed blocked" for vehicle in unplaced],
        f"{stuck.identity} (filler) stood still for 5 seconds or more",
        "only 11 vehicles are clearly seen, at least 12 are needed",
    ]
