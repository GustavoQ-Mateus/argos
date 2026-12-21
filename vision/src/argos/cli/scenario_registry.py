from collections.abc import Collection
from pathlib import Path

from argos.evaluation.generator.collect import CollectedScenario, collect_scenarios
from argos.platform.cloud import service
from argos.platform.manifest.service import NewEntry, add_file, forget_folder

SCENARIOS_FOLDER = "scenarios"


def register_scenarios(data_dir: Path, manifest_path: Path, problem_keys: Collection[str]) -> list[CollectedScenario]:
    scenarios = data_dir / SCENARIOS_FOLDER
    collected = collect_scenarios(data_dir / service.DATA_SUBFOLDER, scenarios, problem_keys)
    for item in collected:
        forget_folder(manifest_path, data_dir, item.folder)
        if not item.passed:
            continue
        entry = NewEntry(
            service.RESULT_ORIGIN,
            service.RESULT_LICENSE,
            service.RESULT_SOURCE_URL,
            scenario=item.scenario,
            seed=item.seed,
            usage=item.usage.value,
        )
        for file in sorted(path for path in item.folder.rglob("*") if path.is_file()):
            add_file(manifest_path, data_dir, file, entry)
    return collected
