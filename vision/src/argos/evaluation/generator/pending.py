import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from argos.evaluation.domain.scenario import ScenarioDefinition, Usage, load_definition
from argos.evaluation.generator.records import REPORT_NAME

GENERATION_ORDER = (Usage.VALIDATION, Usage.EVALUATION, Usage.SHOWCASE)


@dataclass(frozen=True, slots=True)
class Backlog:
    to_generate: list[str]
    rejected: dict[str, list[str]]


def read_report(report: Path) -> dict[str, Any]:
    try:
        content = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return cast(dict[str, Any], content) if isinstance(content, dict) else {}


def in_generation_order(definitions: Path) -> list[ScenarioDefinition]:
    loaded = [load_definition(path) for path in definitions.glob("*.json")]
    return sorted(loaded, key=lambda definition: (GENERATION_ORDER.index(definition.usage), definition.id))


def backlog(definitions: Path, generated: Path) -> Backlog:
    to_generate: list[str] = []
    rejected: dict[str, list[str]] = {}
    for definition in in_generation_order(definitions):
        report = read_report(generated / definition.id / REPORT_NAME)
        if report.get("seed") != definition.seed:
            to_generate.append(definition.id)
        elif report.get("passed") is not True:
            rejected[definition.id] = [str(problem) for problem in report.get("problems", [])]
    return Backlog(to_generate, rejected)
