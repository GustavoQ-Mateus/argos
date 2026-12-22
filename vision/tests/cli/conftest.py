import time
import tkinter
from collections.abc import Iterator
from pathlib import Path

import pytest

from argos.cli import main, manifest_commands
from argos.platform.manifest.model import Manifest
from argos.platform.manifest.store import write_manifest


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    manifest_path = tmp_path / "data-manifest.json"
    write_manifest(Manifest.empty(), manifest_path)
    monkeypatch.setattr(main, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(manifest_commands, "MANIFEST_PATH", manifest_path)
    monkeypatch.chdir(tmp_path)
    return tmp_path


OPEN_ATTEMPTS = 5
OPEN_PAUSE_SECONDS = 0.5


@pytest.fixture
def root() -> Iterator[tkinter.Tk]:
    failure = ""
    for _ in range(OPEN_ATTEMPTS):
        try:
            screen = tkinter.Tk()
        except tkinter.TclError as error:
            failure = str(error)
            time.sleep(OPEN_PAUSE_SECONDS)
            continue
        yield screen
        screen.destroy()
        return
    pytest.skip(f"no screen to draw on: {failure}")
