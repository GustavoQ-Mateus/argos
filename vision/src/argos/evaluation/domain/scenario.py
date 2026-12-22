import json
import re
from dataclasses import dataclass, fields
from enum import StrEnum
from pathlib import Path

SCENARIO_ID_PATTERN = re.compile(r"[a-z0-9]+")
MEASURED_FRAMES_PER_SECOND = 10
MEASURED_DURATION_SECONDS = 60
SHOWCASE_FRAMES_PER_SECOND = 30
SHOWCASE_DURATION_RANGE = range(30, 61)


class ScenarioError(ValueError):
    pass


class Usage(StrEnum):
    VALIDATION = "validation"
    EVALUATION = "evaluation"
    SHOWCASE = "showcase"


class Weather(StrEnum):
    SUNNY = "sunny"
    CLOUDY = "cloudy"
    RAINY = "rainy"
    NIGHT = "night"


@dataclass(frozen=True, slots=True)
class ScenarioDefinition:
    id: str
    usage: Usage
    seed: int
    weather: Weather
    duration_seconds: int
    frames_per_second: int

    def __post_init__(self) -> None:
        if not SCENARIO_ID_PATTERN.fullmatch(self.id):
            raise ScenarioError("a scenario id takes only lower case letters and digits")
        if self.seed < 0:
            raise ScenarioError("a seed cannot be negative")
        if self.usage == Usage.SHOWCASE:
            if self.frames_per_second != SHOWCASE_FRAMES_PER_SECOND:
                raise ScenarioError(f"the showcase runs at {SHOWCASE_FRAMES_PER_SECOND} frames per second")
            if self.duration_seconds not in SHOWCASE_DURATION_RANGE:
                raise ScenarioError("the showcase lasts from 30 to 60 seconds")
            return
        if self.frames_per_second != MEASURED_FRAMES_PER_SECOND:
            raise ScenarioError(f"a measured scenario runs at {MEASURED_FRAMES_PER_SECOND} frames per second")
        if self.duration_seconds != MEASURED_DURATION_SECONDS:
            raise ScenarioError(f"a measured scenario lasts {MEASURED_DURATION_SECONDS} seconds")


def load_definition(path: Path) -> ScenarioDefinition:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        expected = {field.name for field in fields(ScenarioDefinition)}
        if set(document) != expected:
            raise ScenarioError(f"{path.name} must have exactly: {', '.join(sorted(expected))}")
        definition = ScenarioDefinition(
            str(document["id"]),
            Usage(document["usage"]),
            int(document["seed"]),
            Weather(document["weather"]),
            int(document["duration_seconds"]),
            int(document["frames_per_second"]),
        )
    except (OSError, TypeError, json.JSONDecodeError) as error:
        raise ScenarioError(f"{path.name} is not a readable scenario definition") from error
    except ValueError as error:
        raise ScenarioError(f"{path.name}: {error}") from error
    if definition.id != path.stem:
        raise ScenarioError(f"{path.name} defines the scenario {definition.id}, the names must match")
    return definition
