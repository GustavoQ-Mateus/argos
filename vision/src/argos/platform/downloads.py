import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

from argos.platform.manifest.service import hash_file

DOWNLOAD_TIMEOUT_SECONDS = 60

Fetch = Callable[[str, Path], None]


class IntegrityError(Exception):
    pass


def download(url: str, destination: Path) -> None:
    with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response, destination.open("wb") as file:
        shutil.copyfileobj(response, file)


def matches(path: Path, sha256: str) -> bool:
    return path.is_file() and hash_file(path) == sha256


def fetch_pinned(url: str, destination: Path, sha256: str, fetch: Fetch = download) -> Path:
    if matches(destination, sha256):
        return destination
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(f"{destination.name}.part")
    fetch(url, partial)
    if not matches(partial, sha256):
        partial.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise IntegrityError(f"{destination.name} does not have the pinned hash, so it was not kept")
    partial.replace(destination)
    return destination
