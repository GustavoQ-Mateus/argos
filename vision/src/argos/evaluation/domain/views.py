from dataclasses import dataclass, replace

from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, Weather

LYING_PROP = "static.prop.travelcase"


@dataclass(frozen=True, slots=True)
class Viewpoint:
    height_meters: float
    lateral_meters: float
    aim_distance_meters: float
    field_of_view_degrees: float


@dataclass(frozen=True, slots=True)
class Sun:
    altitude_degrees: float
    degrees_from_camera_heading: float


@dataclass(frozen=True, slots=True)
class View:
    profile: str
    viewpoint: Viewpoint
    spot_offset: int = 0
    sun: Sun | None = None
    junction: int | None = None


@dataclass(frozen=True, slots=True)
class SampleVariant:
    name: str
    seed: int
    weather: Weather
    cargo: str
    view: View


MEASURED_VIEW = View("AutomotiveHDRClean", Viewpoint(6.0, 6.0, 18.0, 70.0))
STANDARD_PROFILE = "GoPro"
STANDARD_SUN = Sun(25.0, 225.0)
SHOWCASE_SEED = 3032
SECOND_CHOICE_SPOT_OFFSET = 2


def standard_view(viewpoint: Viewpoint, spot_offset: int = 0) -> View:
    return View(STANDARD_PROFILE, viewpoint, spot_offset, STANDARD_SUN)


def junction_view(rank: int) -> View:
    return replace(standard_view(Viewpoint(4.0, 5.0, 12.0, 60.0)), junction=rank)


SHOWCASE_VIEW = junction_view(0)


def sample(name: str, cargo: str, view: View) -> SampleVariant:
    return SampleVariant(name, SHOWCASE_SEED, Weather.SUNNY, cargo, view)


SAMPLE_VARIANTS = (
    sample("a", "static.prop.travelcase", junction_view(0)),
    sample("b", "static.prop.travelcase", junction_view(1)),
    sample("c", "static.prop.briefcase", junction_view(2)),
    sample("d", "static.prop.travelcase", standard_view(Viewpoint(3.5, 6.0, 9.0, 40.0), SECOND_CHOICE_SPOT_OFFSET)),
    sample("e", "static.prop.guitarcase", standard_view(Viewpoint(3.2, 5.5, 8.0, 40.0), SECOND_CHOICE_SPOT_OFFSET)),
)


def view_for(definition: ScenarioDefinition) -> View:
    return SHOWCASE_VIEW if definition.usage == Usage.SHOWCASE else MEASURED_VIEW


def lies_flat(prop: str, usage: Usage) -> bool:
    return usage == Usage.SHOWCASE or prop == LYING_PROP
