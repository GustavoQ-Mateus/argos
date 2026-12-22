from dataclasses import dataclass
from pathlib import Path

from argos.platform.downloads import Fetch, IntegrityError, download, fetch_pinned, matches


class ModelMissingError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PinnedFile:
    name: str
    url: str
    sha256: str


@dataclass(frozen=True, slots=True)
class PinnedModel:
    name: str
    version: str
    license: str
    origin: str
    files: tuple[PinnedFile, ...]


def model_folder(model: PinnedModel, models_dir: Path) -> Path:
    return models_dir / model.name / model.version


def fetch_model(model: PinnedModel, models_dir: Path, fetch: Fetch = download) -> Path:
    folder = model_folder(model, models_dir)
    for file in model.files:
        fetch_pinned(file.url, folder / file.name, file.sha256, fetch)
    return folder


def require_model(model: PinnedModel, models_dir: Path) -> Path:
    folder = model_folder(model, models_dir)
    for file in model.files:
        path = folder / file.name
        if not path.is_file():
            raise ModelMissingError(f"{model.name} is not here yet, run: argos models fetch")
        if not matches(path, file.sha256):
            raise IntegrityError(f"{file.name} of {model.name} does not have the pinned hash, so it was not opened")
    return folder
