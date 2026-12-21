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
    traffic: bool = False


MEASURED_VIEW = View("AutomotiveHDRClean", Viewpoint(6.0, 6.0, 18.0, 70.0))
SHOWCASE_VIEW = View("AutomotiveHDRClean", Viewpoint(4.0, 5.0, 12.0, 60.0))
SAMPLE_VARIANTS = (
    SampleVariant(
        "a",
        3032,
        Weather.SUNNY,
        "static.prop.travelcase",
        View("LegacyCCD", Viewpoint(3.5, 5.0, 12.0, 60.0), 0),
        traffic=True,
    ),
    SampleVariant(
        "b",
        3018,
        Weather.SUNNY,
        "static.prop.guitarcase",
        View("Cinematic", Viewpoint(4.5, 6.0, 14.0, 60.0), 1, Sun(18.0, 90.0)),
    ),
    SampleVariant(
        "c",
        3011,
        Weather.CLOUDY,
        "static.prop.briefcase",
        View("AutomotiveHDRClean", Viewpoint(3.0, 4.5, 10.0, 55.0), 2),
    ),
    SampleVariant(
        "d",
        3032,
        Weather.SUNNY,
        "static.prop.travelcase",
        View("GoPro", Viewpoint(5.0, 6.0, 16.0, 60.0), 3, Sun(25.0, 225.0)),
        traffic=True,
    ),
    SampleVariant(
        "e", 3063, Weather.SUNNY, "static.prop.briefcase", View("Dashcam", Viewpoint(2.5, 5.0, 11.0, 65.0), 4)
    ),
)


def view_for(definition: ScenarioDefinition) -> View:
    return SHOWCASE_VIEW if definition.usage == Usage.SHOWCASE else MEASURED_VIEW


def lies_flat(prop: str, usage: Usage) -> bool:
    return usage == Usage.SHOWCASE or prop == LYING_PROP
