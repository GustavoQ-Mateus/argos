import hashlib
from pathlib import Path

import pytest

from argos.platform.downloads import IntegrityError
from argos.platform.models import (
    ModelMissingError,
    PinnedFile,
    PinnedModel,
    fetch_model,
    require_model,
)

CONTENTS = {"config.json": b"{}", "model.safetensors": b"weights"}


def pinned(contents: dict[str, bytes]) -> PinnedModel:
    files = tuple(
        PinnedFile(name, f"https://example.test/{name}", hashlib.sha256(content).hexdigest())
        for name, content in contents.items()
    )
    return PinnedModel("example", "1", "Apache-2.0", "Example authors", files)


class FakeDownload:
    def __init__(self, contents: dict[str, bytes]) -> None:
        self.contents = contents
        self.urls: list[str] = []

    def __call__(self, url: str, destination: Path) -> None:
        self.urls.append(url)
        destination.write_bytes(self.contents[url.rsplit("/", 1)[1]])


def test_every_file_is_downloaded_from_its_pinned_address(tmp_path: Path) -> None:
    download = FakeDownload(CONTENTS)

    folder = fetch_model(pinned(CONTENTS), tmp_path, download)

    assert folder == tmp_path / "example" / "1"
    assert {path.name: path.read_bytes() for path in folder.iterdir()} == CONTENTS
    assert download.urls == [f"https://example.test/{name}" for name in CONTENTS]


def test_files_already_verified_are_not_downloaded_again(tmp_path: Path) -> None:
    fetch_model(pinned(CONTENTS), tmp_path, FakeDownload(CONTENTS))
    download = FakeDownload(CONTENTS)

    fetch_model(pinned(CONTENTS), tmp_path, download)

    assert download.urls == []


@pytest.mark.parametrize("tampered", sorted(CONTENTS))
def test_a_download_with_another_hash_is_refused_and_not_kept(tmp_path: Path, tampered: str) -> None:
    download = FakeDownload({**CONTENTS, tampered: b"tampered"})

    with pytest.raises(IntegrityError, match=tampered):
        fetch_model(pinned(CONTENTS), tmp_path, download)

    assert not list(tmp_path.rglob(tampered))
    assert not list(tmp_path.rglob("*.part"))


def test_a_model_changed_on_disk_is_refused_before_it_is_opened(tmp_path: Path) -> None:
    folder = fetch_model(pinned(CONTENTS), tmp_path, FakeDownload(CONTENTS))
    (folder / "model.safetensors").write_bytes(b"changed")

    with pytest.raises(IntegrityError, match=r"model\.safetensors"):
        require_model(pinned(CONTENTS), tmp_path)


def test_a_verified_model_is_opened_from_its_folder(tmp_path: Path) -> None:
    folder = fetch_model(pinned(CONTENTS), tmp_path, FakeDownload(CONTENTS))

    assert require_model(pinned(CONTENTS), tmp_path) == folder


def test_a_model_never_fetched_says_which_command_fetches_it(tmp_path: Path) -> None:
    with pytest.raises(ModelMissingError, match="argos models fetch"):
        require_model(pinned(CONTENTS), tmp_path)
