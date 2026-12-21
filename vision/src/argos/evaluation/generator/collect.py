import json
import shutil
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

from argos.evaluation.domain.scenario import Usage
from argos.evaluation.generator.records import REPORT_NAME

SCENARIOS_KEY_PREFIX = "results/scenarios/"
SESSIONS_PATTERN = "session-*/results/scenarios/*"


@dataclass(frozen=True, slots=True)
class CollectedScenario:
    scenario: str
    seed: int
    usage: Usage
    passed: bool
    folder: Path


def damaged_scenarios(problem_keys: Collection[str]) -> set[str]:
    return {key.split("/")[2] for key in problem_keys if key.startswith(SCENARIOS_KEY_PREFIX)}


def latest_attempts(sessions: Path, skipped: set[str]) -> dict[str, Path]:
    found: dict[str, Path] = {}
    for folder in sorted(sessions.glob(SESSIONS_PATTERN)):
        if folder.name not in skipped and (folder / REPORT_NAME).is_file():
            found[folder.name] = folder
    return found


def same_report(first: Path, second: Path) -> bool:
    return first.is_file() and first.read_bytes() == second.read_bytes()


def collect_scenarios(sessions: Path, scenarios: Path, problem_keys: Collection[str]) -> list[CollectedScenario]:
    collected: list[CollectedScenario] = []
    for scenario, source in sorted(latest_attempts(sessions, damaged_scenarios(problem_keys)).items()):
        destination = scenarios / scenario
        if same_report(destination / REPORT_NAME, source / REPORT_NAME):
            continue
        shutil.rmtree(destination, ignore_errors=True)
        shutil.copytree(source, destination)
        report = json.loads((source / REPORT_NAME).read_text(encoding="utf-8"))
        collected.append(
            CollectedScenario(scenario, report["seed"], Usage(report["usage"]), report["passed"] is True, destination)
        )
    return collected
