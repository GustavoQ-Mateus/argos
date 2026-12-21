from argos.evaluation.domain.acceptance import check_scenario, is_countable
from argos.evaluation.domain.ground_truth import VehicleAnnotation
from argos.evaluation.domain.planner import PlannedVehicle, Role, ScenarioPlan, plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather
from argos.vision import BoundingBox

MEASURED = ScenarioDefinition("val01", Usage.VALIDATION, 5, Weather.SUNNY, 60, 10)
SHOWCASE = ScenarioDefinition("showcase01", Usage.SHOWCASE, 5, Weather.SUNNY, 40, 30)
FRAME_WIDTH = 1920


def seen(identity: str, width: int = 100, share: float = 0.9, cargo: int = 0) -> VehicleAnnotation:
    return VehicleAnnotation(identity, BoundingBox(10, 10, width, 60), 4000, share, cargo, share)


def good_frames(plan: ScenarioPlan, width: int = 100, frames: int = 20) -> list[list[VehicleAnnotation]]:
    everyone = [seen(vehicle.identity, width, cargo=200 if vehicle.cargo else 0) for vehicle in plan.vehicles]
    return [everyone for _ in range(frames)]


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

    assert check_scenario(plan, good_frames(plan, frames=600), FRAME_WIDTH) == []


def test_missing_frames_are_reported() -> None:
    plan = plan_scenario(MEASURED)

    problems = check_scenario(plan, good_frames(plan, frames=599), FRAME_WIDTH)

    assert problems == ["the recording has 599 frames, not 600"]


def test_a_key_vehicle_that_never_shows_up_is_reported() -> None:
    plan = plan_scenario(MEASURED)
    lookalike = vehicle_of(plan, Role.SAME_MODEL_AND_COLOR)

    problems = check_scenario(plan, without(good_frames(plan, frames=600), lookalike.identity), FRAME_WIDTH)

    assert problems == [f"{lookalike.identity} ({lookalike.role}) is not clearly seen"]


def test_cargo_that_cannot_be_seen_on_the_roof_is_reported() -> None:
    plan = plan_scenario(MEASURED)
    target = vehicle_of(plan, Role.TARGET)
    frames = [
        [seen(item.identity) if item.identity == target.identity else item for item in frame]
        for frame in good_frames(plan, frames=600)
    ]

    problems = check_scenario(plan, frames, FRAME_WIDTH)

    assert problems == [f"the cargo of {target.identity} ({target.role}) is not clearly seen"]


def test_fewer_than_twelve_vehicles_in_the_picture_is_reported() -> None:
    plan = plan_scenario(MEASURED)
    fillers = [vehicle.identity for vehicle in plan.vehicles if vehicle.role == Role.FILLER]
    frames = good_frames(plan, frames=600)
    for identity in fillers[:3]:
        frames = without(frames, identity)

    problems = check_scenario(plan, frames, FRAME_WIDTH)

    assert problems == ["only 11 vehicles are clearly seen, at least 12 are needed"]


def test_in_the_showcase_the_target_has_to_fill_a_quarter_of_the_width() -> None:
    plan = plan_scenario(SHOWCASE)

    small = check_scenario(plan, good_frames(plan, width=479, frames=1200), FRAME_WIDTH)
    large = check_scenario(plan, good_frames(plan, width=480, frames=1200), FRAME_WIDTH)

    assert small == ["the target never fills a quarter of the frame width"]
    assert large == []
