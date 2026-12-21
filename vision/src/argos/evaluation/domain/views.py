from dataclasses import dataclass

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


def standard_view(viewpoint: Viewpoint, spot_offset: int = 0) -> View:
    return View(STANDARD_PROFILE, viewpoint, spot_offset, STANDARD_SUN)


SHOWCASE_VIEW = standard_view(Viewpoint(4.0, 5.0, 12.0, 60.0))


def sample(name: str, cargo: str, viewpoint: Viewpoint, spot_offset: int) -> SampleVariant:
    return SampleVariant(name, SHOWCASE_SEED, Weather.SUNNY, cargo, standard_view(viewpoint, spot_offset))


SAMPLE_VARIANTS = (
    sample("a", "static.prop.travelcase", Viewpoint(5.0, 7.0, 13.0, 40.0), 1),
    sample("b", "static.prop.guitarcase", Viewpoint(3.5, 6.0, 9.0, 40.0), 2),
    sample("c", "static.prop.briefcase", Viewpoint(4.0, 6.0, 11.0, 40.0), 5),
    sample("d", "static.prop.travelcase", Viewpoint(3.0, 6.5, 10.0, 45.0), 4),
    sample("e", "static.prop.guitarcase", Viewpoint(6.0, 7.0, 13.0, 35.0), 1),
)


def view_for(definition: ScenarioDefinition) -> View:
    return SHOWCASE_VIEW if definition.usage == Usage.SHOWCASE else MEASURED_VIEW


def lies_flat(prop: str, usage: Usage) -> bool:
    return usage == Usage.SHOWCASE or prop == LYING_PROP
