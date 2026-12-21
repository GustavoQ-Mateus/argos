import itertools
from collections import Counter

import pytest

from argos.evaluation.domain.catalogue import EXCLUDED_MODELS, MODELS, is_suv, model_named
from argos.evaluation.domain.planner import CARGO_PROPS, VEHICLES_PER_SCENARIO, PlannedVehicle, Role, plan_scenario
from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather

SEEDS = range(200)


def definition(seed: int, usage: Usage = Usage.VALIDATION) -> ScenarioDefinition:
    showcase = usage == Usage.SHOWCASE
    return ScenarioDefinition("s1", usage, seed, Weather.SUNNY, 40 if showcase else 60, 30 if showcase else 10)


def of_role(vehicles: tuple[PlannedVehicle, ...], role: Role) -> list[PlannedVehicle]:
    return [vehicle for vehicle in vehicles if vehicle.role == role]


def test_the_same_seed_gives_the_same_plan_and_another_seed_another_one() -> None:
    assert plan_scenario(definition(7)) == plan_scenario(definition(7))
    assert plan_scenario(definition(7)) != plan_scenario(definition(8))


@pytest.mark.parametrize("seed", SEEDS)
def test_every_plan_has_the_target_and_the_lookalikes_of_the_spec(seed: int) -> None:
    vehicles = plan_scenario(definition(seed)).vehicles
    target = of_role(vehicles, Role.TARGET)

    assert len(vehicles) == VEHICLES_PER_SCENARIO >= 12
    assert len(target) == 1
    assert target[0].model in ("vehicle.nissan.patrol", "vehicle.kia.niro")
    assert target[0].cargo in CARGO_PROPS
    same = of_role(vehicles, Role.SAME_MODEL_AND_COLOR)
    assert len(same) == 2
    assert all((v.model, v.color, v.cargo) == (target[0].model, target[0].color, None) for v in same)
    other_color = of_role(vehicles, Role.SUV_OTHER_COLOR_WITH_CARGO)
    assert len(other_color) == 1
    assert is_suv(other_color[0].model)
    assert other_color[0].color != target[0].color
    assert other_color[0].cargo in CARGO_PROPS
    other_body = of_role(vehicles, Role.OTHER_BODY_SAME_COLOR)
    assert len(other_body) == 1
    assert not is_suv(other_body[0].model)
    assert model_named(other_body[0].model).paintable
    assert other_body[0].color == target[0].color


@pytest.mark.parametrize("seed", SEEDS)
def test_only_the_target_is_a_suv_of_its_colour_with_cargo(seed: int) -> None:
    vehicles = plan_scenario(definition(seed)).vehicles
    target = of_role(vehicles, Role.TARGET)[0]

    matching = [v for v in vehicles if is_suv(v.model) and v.color == target.color and v.cargo is not None]

    assert matching == [target]


@pytest.mark.parametrize("seed", SEEDS)
def test_no_excluded_model_is_used_and_cargo_only_goes_on_suvs(seed: int) -> None:
    vehicles = plan_scenario(definition(seed)).vehicles

    assert not {vehicle.model for vehicle in vehicles} & set(EXCLUDED_MODELS)
    assert all(is_suv(vehicle.model) for vehicle in vehicles if vehicle.cargo is not None)
    assert all(model_named(v.model).paintable or v.color is None for v in vehicles)
    assert len({vehicle.identity for vehicle in vehicles}) == len(vehicles)


def test_entries_are_spread_over_the_scenario_and_start_before_the_recording() -> None:
    entries = [vehicle.entry_seconds for vehicle in plan_scenario(definition(3)).vehicles]

    assert entries == sorted(entries)
    assert entries[0] < 0
    assert entries[-1] < 60
    assert min(later - earlier for earlier, later in itertools.pairwise(entries)) >= 3.0


def test_the_target_enters_neither_first_nor_last() -> None:
    positions = Counter(
        next(i for i, v in enumerate(plan_scenario(definition(seed)).vehicles) if v.role == Role.TARGET)
        for seed in SEEDS
    )

    assert 0 not in positions
    assert VEHICLES_PER_SCENARIO - 1 not in positions
    assert len(positions) > 3


def test_large_vehicles_are_among_the_models_but_never_key_vehicles() -> None:
    large = [model.name for model in MODELS if model.large]
    used = {v.model for seed in SEEDS for v in plan_scenario(definition(seed)).vehicles if v.role == Role.FILLER}
    key = {v.model for seed in SEEDS for v in plan_scenario(definition(seed)).vehicles if v.role != Role.FILLER}

    assert set(large) <= used
    assert not set(large) & key
