import json
from pathlib import Path

from argos.evaluation.domain.scenario import load_definition
from argos.evaluation.generator.records import REPORT_NAME


def passed(report: Path) -> bool:
    try:
        return json.loads(report.read_text(encoding="utf-8")).get("passed") is True
    except (OSError, json.JSONDecodeError):
        return False


def pending_scenarios(definitions: Path, generated: Path) -> list[str]:
    identifiers = [load_definition(path).id for path in sorted(definitions.glob("*.json"))]
    return [identifier for identifier in identifiers if not passed(generated / identifier / REPORT_NAME)]
