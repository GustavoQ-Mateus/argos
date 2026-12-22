import hashlib
import json
from pathlib import Path

import pytest
from tests.platform.manifest.support import contract_errors
from typer.testing import CliRunner

from argos.cli import model_commands
from argos.cli.main import app
from argos.platform.models import PinnedFile, PinnedModel

runner = CliRunner()
WEIGHTS = b"weights"
MODEL = PinnedModel(
    "example",
    "1",
    "Apache-2.0",
    "Example authors",
    (PinnedFile("weights.bin", "https://example.test/weights.bin", hashlib.sha256(WEIGHTS).hexdigest()),),
)


@pytest.fixture
def already_downloaded(project: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(model_commands, "MANIFEST_PATH", project / "data-manifest.json")
    monkeypatch.setattr(model_commands, "PINNED_MODELS", (MODEL,))
    weights = project / "data" / "models" / "example" / "1" / "weights.bin"
    weights.parent.mkdir(parents=True)
    weights.write_bytes(WEIGHTS)
    return project


def test_fetch_registers_each_weight_with_its_origin_license_and_hash(already_downloaded: Path) -> None:
    result = runner.invoke(app, ["models", "fetch"])

    assert result.exit_code == 0, result.stderr
    manifest = json.loads((already_downloaded / "data-manifest.json").read_text(encoding="utf-8"))
    entry = manifest["files"][0]
    assert entry["path"] == "models/example/1/weights.bin"
    assert (entry["origin"], entry["license"]) == ("Example authors", "Apache-2.0")
    assert entry["sha256"] == MODEL.files[0].sha256
    assert entry["source_url"] == "https://example.test/weights.bin"
    assert not contract_errors(manifest)


def test_fetch_run_twice_keeps_one_entry_per_file(already_downloaded: Path) -> None:
    runner.invoke(app, ["models", "fetch"])

    result = runner.invoke(app, ["models", "fetch"])

    assert result.exit_code == 0, result.stderr
    manifest = json.loads((already_downloaded / "data-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) == 1
