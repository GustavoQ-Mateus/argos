import json
import shutil
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from pathlib import Path

from argos.evaluation.domain.scenario import Usage
from argos.evaluation.generator.records import REPORT_NAME

SCENARIOS_KEY_PREFIX = "results/scenarios/"
SESSIONS_PATTERN = "session-*/results/scenarios/*"
PARTIAL_SUFFIX = ".partial"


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


def copied_files(source: Path, destination: Path) -> list[Path] | None:
    if not same_report(destination / REPORT_NAME, source / REPORT_NAME):
        return None
    pairs = [(file, destination / file.relative_to(source)) for file in source.rglob("*") if file.is_file()]
    if not all(copy.is_file() and copy.stat().st_size == file.stat().st_size for file, copy in pairs):
        return None
    return [copy for _, copy in pairs]


def replace_folder(source: Path, destination: Path) -> None:
    holding = destination.parent.with_name(f"{destination.parent.name}{PARTIAL_SUFFIX}")
    partial = holding / destination.name
    shutil.rmtree(partial, ignore_errors=True)
    shutil.copytree(source, partial)
    shutil.rmtree(destination, ignore_errors=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial.rename(destination)
    shutil.rmtree(holding, ignore_errors=True)


def collect_scenarios(
    sessions: Path,
    scenarios: Path,
    problem_keys: Collection[str],
    manifest_is_current: Callable[[Path, Sequence[Path], bool], bool],
) -> list[CollectedScenario]:
    collected: list[CollectedScenario] = []
    for scenario, source in sorted(latest_attempts(sessions, damaged_scenarios(problem_keys)).items()):
        destination = scenarios / scenario
        report = json.loads((source / REPORT_NAME).read_text(encoding="utf-8"))
        passed = report["passed"] is True
        files = copied_files(source, destination)
        if files is not None and manifest_is_current(destination, files, passed):
            continue
        replace_folder(source, destination)
        collected.append(CollectedScenario(scenario, report["seed"], Usage(report["usage"]), passed, destination))
    return collected
