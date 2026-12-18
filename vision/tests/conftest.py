import os
from collections.abc import Iterator

import pytest

from argos.platform.logs import reset_logging


@pytest.fixture(autouse=True)
def clean_argos_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    for name in [name for name in os.environ if name.upper().startswith("ARGOS_")]:
        monkeypatch.delenv(name)
    yield
    reset_logging()
