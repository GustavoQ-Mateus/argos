import shutil
import subprocess
import sys
from pathlib import Path

import pytest

VISION_ROOT = Path(__file__).resolve().parents[2]
CONFIG_FILE = VISION_ROOT / ".importlinter"
PACKAGES = [
    "argos",
    "argos/vision",
    "argos/vision/domain",
    "argos/vision/adapters",
    "argos/matching",
    "argos/matching/domain",
    "argos/evaluation",
    "argos/evaluation/domain",
    "argos/evaluation/domain/validation",
    "argos/evaluation/probe",
    "argos/evaluation/generator",
    "argos/platform",
    "argos/platform/cloud",
    "argos/cli",
    "argos/contract",
]
VALIDATION = "argos/evaluation/domain/validation"
RUN_LINTER = "from importlinter.cli import lint_imports_command; lint_imports_command()"

FORBIDDEN_IMPORTS = [
    ("domain-purity", "argos/vision/domain/leak.py", "import argos.platform"),
    ("domain-purity", "argos/matching/domain/leak.py", "from argos import cli"),
    ("domain-purity", "argos/evaluation/domain/leak.py", "import mlflow"),
    ("domain-purity", "argos/vision/domain/leak.py", "import torch"),
    ("domain-purity", "argos/vision/domain/leak.py", "import cv2"),
    ("domain-purity", "argos/vision/domain/leak.py", "import carla"),
    ("domain-purity", "argos/vision/domain/leak.py", "import socket"),
    ("domain-purity", "argos/vision/domain/leak.py", "import sqlite3"),
    ("domain-purity", "argos/matching/domain/leak.py", "import requests"),
    ("domain-purity", "argos/matching/domain/leak.py", "import argos.contract"),
    ("domain-purity", "argos/vision/domain/leak.py", "from google.protobuf import json_format"),
    ("no-evaluation", "argos/vision/leak.py", "import argos.evaluation"),
    ("no-evaluation", "argos/matching/leak.py", "from argos.evaluation import domain"),
    ("vision-not-matching", "argos/vision/leak.py", "import argos.matching"),
    ("matching-public-vision-only", "argos/matching/leak.py", "import argos.vision.domain"),
    ("matching-public-vision-only", "argos/matching/leak.py", "from argos.vision import domain"),
    ("carla-only-in-the-simulation-adapter", "argos/evaluation/probe/leak.py", "import carla"),
    ("carla-only-in-the-simulation-adapter", "argos/platform/leak.py", "import carla"),
    ("carla-only-in-the-simulation-adapter", "argos/cli/leak.py", "from carla import Client"),
    ("models-only-in-the-model-adapter", "argos/evaluation/probe/leak.py", "import torch"),
    ("carla-only-in-the-simulation-adapter", "argos/evaluation/generator/leak.py", "import carla"),
    ("models-only-in-the-model-adapter", "argos/evaluation/generator/leak.py", "import torch"),
    ("models-only-in-the-model-adapter", "argos/cli/leak.py", "from transformers import AutoModel"),
    ("models-only-in-the-model-adapter", "argos/platform/leak.py", "import torchvision"),
    ("vision-model-libraries-only-in-adapters", "argos/vision/domain/leak.py", "import rfdetr"),
    ("vision-model-libraries-only-in-adapters", "argos/vision/domain/leak.py", "from trackers import OCSORTTracker"),
    ("vision-model-libraries-only-in-adapters", "argos/vision/domain/leak.py", "import supervision"),
    ("vision-model-libraries-only-in-adapters", "argos/vision/domain/leak.py", "import transformers"),
    ("vision-model-libraries-only-in-adapters", "argos/matching/leak.py", "import rfdetr"),
    ("vision-model-libraries-only-in-adapters", "argos/cli/leak.py", "import trackers"),
    ("vision-model-libraries-only-in-adapters", "argos/platform/leak.py", "import supervision"),
    ("validation-metrics-without-vision", f"{VALIDATION}/leak.py", "import argos.vision"),
    ("validation-metrics-without-vision", f"{VALIDATION}/leak.py", "from argos.vision import BoundingBox"),
    ("no-opencv", "argos/vision/adapters/leak.py", "import cv2"),
    ("no-opencv", "argos/evaluation/generator/leak.py", "from cv2 import imread"),
    ("no-cli", "argos/vision/leak.py", "import argos.cli"),
    ("no-cli", "argos/matching/leak.py", "import argos.cli"),
    ("no-cli", "argos/evaluation/leak.py", "import argos.cli"),
    ("cloud-outside-contexts", "argos/vision/leak.py", "import argos.platform.cloud"),
    ("cloud-outside-contexts", "argos/matching/leak.py", "from argos.platform import cloud"),
    ("cloud-outside-contexts", "argos/evaluation/leak.py", "import argos.platform.cloud"),
]


def run_linter(working_directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", RUN_LINTER, "--config", str(CONFIG_FILE)],
        cwd=working_directory,
        capture_output=True,
        text=True,
        check=False,
    )


def build_temporary_packages(root: Path) -> None:
    for package in PACKAGES:
        directory = root / package
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "__init__.py").write_text("")


def test_real_package_keeps_every_contract() -> None:
    result = run_linter(VISION_ROOT)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "Contracts: 11 kept, 0 broken." in result.stdout


@pytest.mark.parametrize(("contract", "file", "statement"), FORBIDDEN_IMPORTS)
def test_forbidden_import_breaks_its_contract(tmp_path: Path, contract: str, file: str, statement: str) -> None:
    build_temporary_packages(tmp_path)
    (tmp_path / file).write_text(statement + "\n")

    result = run_linter(tmp_path)

    assert result.returncode != 0
    broken = [line for line in result.stdout.splitlines() if "BROKEN" in line]
    assert broken, result.stdout
    expected = {
        "domain-purity": "domain does not import",
        "no-evaluation": "vision and matching do not import evaluation",
        "vision-not-matching": "vision does not import matching",
        "matching-public-vision-only": "matching imports only the public interface",
        "no-cli": "no context imports cli",
        "carla-only-in-the-simulation-adapter": "only the simulation adapter imports carla",
        "cloud-outside-contexts": "no context imports the cloud tooling",
        "models-only-in-the-model-adapter": "only adapters import the model libraries",
        "vision-model-libraries-only-in-adapters": "only the vision adapters import",
        "no-opencv": "no code of the project imports opencv",
        "validation-metrics-without-vision": "validation metrics do not import vision",
    }[contract]
    assert any(expected in line for line in broken), result.stdout


def test_matching_importing_public_vision_passes_even_when_vision_imports_its_submodules(tmp_path: Path) -> None:
    build_temporary_packages(tmp_path)
    (tmp_path / "argos/vision/__init__.py").write_text("from argos.vision import domain\n")
    (tmp_path / "argos/matching/leak.py").write_text("import argos.vision\n")

    result = run_linter(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr


def test_temporary_packages_alone_keep_every_contract(tmp_path: Path) -> None:
    build_temporary_packages(tmp_path)

    result = run_linter(tmp_path)

    shutil.rmtree(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
