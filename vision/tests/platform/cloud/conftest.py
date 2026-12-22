from pathlib import Path

import pytest
from tests.platform.cloud.support import ACCOUNT, FakeCloud

from argos.platform.cloud.service import CloudContext, build_context
from argos.platform.manifest.model import Manifest
from argos.platform.manifest.store import write_manifest


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    files = {
        "vision/pyproject.toml": b"[project]\n",
        "vision/uv.lock": b"version = 1\n",
        "vision/src/argos/__init__.py": b"",
        "vision/src/argos/module.py": b"VALUE = 1\r\n",
        "infra/machine/run.sh": b"#!/bin/bash\r\ntrue\r\n",
        "infra/machine/pins.env": b"CARLA_IMAGE=example\n",
        "vision/scenarios/val01.json": b'{"id": "val01"}\n',
    }
    for name, content in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes(content)
    return tmp_path


@pytest.fixture
def cloud() -> FakeCloud:
    return FakeCloud()


@pytest.fixture
def context(cloud: FakeCloud, repository: Path) -> CloudContext:
    manifest_path = repository / "vision" / "data-manifest.json"
    write_manifest(Manifest.empty(), manifest_path)
    return build_context(cloud, repository, repository / "data", manifest_path, None, ACCOUNT)
