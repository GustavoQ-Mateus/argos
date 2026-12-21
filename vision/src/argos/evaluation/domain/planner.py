import random
from dataclasses import dataclass
from enum import StrEnum

from argos.evaluation.domain.catalogue import MODELS, PAINTS, VehicleModel, is_suv
from argos.evaluation.domain.scenario import ScenarioDefinition
from argos.vision import BodyStyle, Color

VEHICLES_PER_SCENARIO = 14
SAME_MODEL_AND_COLOR_COUNT = 2
CARGO_PROPS = ("static.prop.travelcase", "static.prop.guitarcase", "static.prop.briefcase")
PRE_ROLL_SECONDS = 6.0
SPOT_CHOICES = 2**30


class Role(StrEnum):
    TARGET = "target"
    SAME_MODEL_AND_COLOR = "same_model_and_color"
    SUV_OTHER_COLOR_WITH_CARGO = "suv_other_color_with_cargo"
    OTHER_BODY_SAME_COLOR = "other_body_same_color"
    FILLER = "filler"


@dataclass(frozen=True, slots=True)
class PlannedVehicle:
    identity: str
    model: str
    color: Color | None
    cargo: str | None
    role: Role
    entry_seconds: float
    lane: int


@dataclass(frozen=True, slots=True)
class ScenarioPlan:
    definition: ScenarioDefinition
    spot_choice: int
    vehicles: tuple[PlannedVehicle, ...]


@dataclass(frozen=True, slots=True)
class Appearance:
    model: str
    color: Color | None
    cargo: str | None
    role: Role


def plan_scenario(definition: ScenarioDefinition) -> ScenarioPlan:
    chooser = random.Random(definition.seed)
    key = key_vehicles(chooser)
    fillers = [filler(chooser) for _ in range(VEHICLES_PER_SCENARIO - len(key))]
    order = arrange(chooser, key, fillers)
    gap = definition.duration_seconds / VEHICLES_PER_SCENARIO
    vehicles = tuple(
        PlannedVehicle(
            f"vehicle-{index + 1:02d}",
            appearance.model,
            appearance.color,
            appearance.cargo,
            appearance.role,
            round(index * gap - PRE_ROLL_SECONDS, 3),
            chooser.randrange(2),
        )
        for index, appearance in enumerate(order)
    )
    return ScenarioPlan(definition, chooser.randrange(SPOT_CHOICES), vehicles)


def key_vehicles(chooser: random.Random) -> list[Appearance]:
    suvs = [model for model in MODELS if model.body_style == BodyStyle.SUV]
    target_model = chooser.choice(suvs).name
    color = chooser.choice(list(PAINTS))
    other_color = chooser.choice([paint for paint in PAINTS if paint != color])
    other_bodies = [model for model in MODELS if passenger_car_without_suv(model)]
    lookalike = Appearance(target_model, color, None, Role.SAME_MODEL_AND_COLOR)
    return [
        Appearance(target_model, color, chooser.choice(CARGO_PROPS), Role.TARGET),
        *[lookalike] * SAME_MODEL_AND_COLOR_COUNT,
        Appearance(
            chooser.choice(suvs).name, other_color, chooser.choice(CARGO_PROPS), Role.SUV_OTHER_COLOR_WITH_CARGO
        ),
        Appearance(chooser.choice(other_bodies).name, color, None, Role.OTHER_BODY_SAME_COLOR),
    ]


def passenger_car_without_suv(model: VehicleModel) -> bool:
    return model.paintable and not model.large and not is_suv(model.name)


def filler(chooser: random.Random) -> Appearance:
    model = chooser.choice(MODELS)
    color = chooser.choice(list(PAINTS)) if model.paintable else None
    return Appearance(model.name, color, None, Role.FILLER)


def arrange(chooser: random.Random, key: list[Appearance], fillers: list[Appearance]) -> list[Appearance]:
    order = [*key, *fillers]
    chooser.shuffle(order)
    target = next(index for index, appearance in enumerate(order) if appearance.role == Role.TARGET)
    if target in (0, len(order) - 1):
        swap = chooser.randrange(1, len(order) - 1)
        order[target], order[swap] = order[swap], order[target]
    return order
