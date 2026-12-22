from collections.abc import Collection, Sequence
from pathlib import Path

from argos.evaluation.generator.collect import CollectedScenario, collect_scenarios
from argos.platform.cloud import service
from argos.platform.manifest.service import NewEntry, add_file, forget_folder
from argos.platform.manifest.store import read_manifest

SCENARIOS_FOLDER = "scenarios"


def register_scenarios(data_dir: Path, manifest_path: Path, problem_keys: Collection[str]) -> list[CollectedScenario]:
    scenarios = data_dir / SCENARIOS_FOLDER

    def is_registered(files: Sequence[Path]) -> bool:
        known = {entry.path for entry in read_manifest(manifest_path).files}
        return all(file.relative_to(data_dir).as_posix() in known for file in files)

    collected = collect_scenarios(data_dir / service.DATA_SUBFOLDER, scenarios, problem_keys, is_registered)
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
