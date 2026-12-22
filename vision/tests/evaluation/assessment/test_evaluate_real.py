import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest
from mlflow import MlflowClient

from argos.cli import evaluate_command
from argos.evaluation.adapters.validation_scenarios import SESSION
from argos.platform.config import REPOSITORY_ROOT, load_settings
from argos.platform.experiments.tracker import tracking_uri

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("ARGOS_REAL_EVALUATION_TEST") != "1",
        reason="set ARGOS_REAL_EVALUATION_TEST=1 to run the real GPU path on copies of two validation scenarios",
    ),
]

LIMITS_FILE = REPOSITORY_ROOT / "vision" / "limits.json"
COPIES = {"val01": "eval01", "val02": "eval02"}
SHARED_FOLDERS = ("models", "tools")
RESULTS = Path("carla-probe") / SESSION / "results"


def link(source: Path, destination: Path) -> None:
    if sys.platform == "win32":
        import _winapi  # pyright: ignore[reportMissingImports]

        _winapi.CreateJunction(str(source), str(destination))  # pyright: ignore[reportUnknownMemberType]
        return
    destination.symlink_to(source, target_is_directory=True)


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_scenario(source: Path, target: Path, name: str) -> None:
    shutil.copytree(source, target)
    for file_name in ("ground-truth.json", "report.json"):
        document: dict[str, Any] = json.loads((target / file_name).read_text(encoding="utf-8"))
        document["scenario"] = name
        document["usage"] = "evaluation"
        (target / file_name).write_text(json.dumps(document), encoding="utf-8")


def register(root: Path, names: list[str]) -> tuple[Path, Path]:
    scenarios = root / RESULTS / "scenarios"
    files = {
        name: {
            path.relative_to(root / RESULTS).as_posix(): sha256_of(path)
            for path in sorted((scenarios / name).rglob("*"))
            if path.is_file()
        }
        for name in names
    }
    manifest = {
        "schema_version": "1.0.0",
        "files": [
            {
                "path": path,
                "sha256": digest,
                "origin": "copy of a validation scenario for the test of the real path",
                "license": "CC-BY-4.0",
                "recorded_at": "2026-12-22T00:00:00Z",
                "scenario": name,
                "seed": 0,
                "usage": "evaluation",
            }
            for name, entries in files.items()
            for path, digest in entries.items()
        ],
    }
    manifest_path = root / "manifest.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    set_path = root / "evaluation-set.json"
    set_path.write_text(json.dumps({"session": SESSION, "scenarios": files}), encoding="utf-8")
    return manifest_path, set_path


@pytest.fixture
def workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    real = load_settings().data_dir
    for folder in SHARED_FOLDERS:
        if not (real / folder).is_dir():
            pytest.skip(f"the folder {folder} is not in the data folder")
        link(real / folder, tmp_path / folder)
    for original, copy in COPIES.items():
        source = real / RESULTS / "scenarios" / original
        if not source.is_dir():
            pytest.skip(f"the scenario {original} is not in the data folder")
        copy_scenario(source, tmp_path / RESULTS / "scenarios" / copy, copy)
    manifest_path, set_path = register(tmp_path, list(COPIES.values()))
    return tmp_path, manifest_path, set_path


def test_the_whole_command_runs_on_the_real_models_and_leaves_a_complete_summary_and_record(
    workspace: tuple[Path, Path, Path],
) -> None:
    data_dir, manifest_path, set_path = workspace
    output = data_dir / "public"

    reproducible = evaluate_command.run(
        data_dir, LIMITS_FILE, output, False, set_path, manifest_path, expected_scenarios=len(COPIES)
    )

    [summary_path] = [*output.glob("evaluation-*.json"), *(data_dir / "evaluation").glob("evaluation-*.json")]
    document = json.loads(summary_path.read_text(encoding="utf-8"))
    report = json.dumps({"reproducibility": document["reproducibility"], "performance": document["performance"]})
    assert reproducible, report
    assert document["reproducibility"] == {"identical": True, "differences": []}
    assert document["sample"]["scenarios"] == len(COPIES)
    assert document["inputs"]["contract_version"] == "argos.vision.v1"
    assert len(document["inputs"]["models"]) >= 2
    assert all(len(model["sha256"]) == 64 for model in document["inputs"]["models"])
    assert document["performance"]["frames_per_second"] > 0
    assert document["performance"]["peak_memory_gigabytes"] > 0
    assert document["performance"]["timed_searches"] == 100
    assert {scenario["name"] for scenario in document["scenarios"]} == set(COPIES.values())
    client = MlflowClient(tracking_uri=tracking_uri(data_dir), registry_uri=tracking_uri(data_dir))
    experiment = client.get_experiment_by_name("argos")
    assert experiment is not None
    [recorded] = client.search_runs([experiment.experiment_id])
    assert recorded.data.tags["argos.run_type"] == "evaluation"
    assert recorded.data.tags["argos.contract_version"] == "argos.vision.v1"
    assert "frames_per_second" in recorded.data.metrics
    assert "detection_ap50" in recorded.data.metrics
