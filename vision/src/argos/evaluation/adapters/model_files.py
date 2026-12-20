import shutil
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from argos.platform.manifest.service import hash_file

DOWNLOAD_TIMEOUT_SECONDS = 60


class ModelIntegrityError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ModelFiles:
    repository: str
    revision: str
    hashes: Mapping[str, str]


def read_checksums(path: Path) -> Mapping[str, str]:
    lines = path.read_text(encoding="utf-8").split("\n")
    return {name: digest for digest, name in (line.split() for line in lines if line.strip())}


SIGLIP2_BASE_256 = ModelFiles(
    "google/siglip2-base-patch16-256",
    "3f9f96cb90da5dbc758b01813f2f6f1aee24c1ab",
    read_checksums(Path(__file__).with_name("siglip2-base-patch16-256.sha256")),
)


def download(url: str, destination: Path) -> None:
    with urllib.request.urlopen(url, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response, destination.open("wb") as file:
        shutil.copyfileobj(response, file)


def fetch_model(model: ModelFiles, models_dir: Path, fetch: Callable[[str, Path], None] = download) -> Path:
    folder = models_dir / model.repository.rsplit("/", 1)[1] / model.revision
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in sorted(model.hashes.items()):
        destination = folder / name
        if destination.is_file() and hash_file(destination) == digest:
            continue
        partial = folder / f"{name}.part"
        fetch(f"https://huggingface.co/{model.repository}/resolve/{model.revision}/{name}", partial)
        if hash_file(partial) != digest:
            partial.unlink()
            destination.unlink(missing_ok=True)
            raise ModelIntegrityError(f"{name} does not have the pinned hash, so the model was not opened")
        partial.replace(destination)
    return folder
