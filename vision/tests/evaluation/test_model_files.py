import hashlib
from pathlib import Path

import pytest

from argos.evaluation.adapters.model_files import (
    SIGLIP2_BASE_256,
    ModelFiles,
    ModelIntegrityError,
    fetch_model,
    read_checksums,
)

CONTENTS = {"config.json": b"{}", "model.safetensors": b"weights"}


def pinned(contents: dict[str, bytes]) -> ModelFiles:
    hashes = {name: hashlib.sha256(content).hexdigest() for name, content in contents.items()}
    return ModelFiles("example/model", "0" * 40, hashes)


class FakeDownload:
    def __init__(self, contents: dict[str, bytes]) -> None:
        self.contents = contents
        self.urls: list[str] = []

    def __call__(self, url: str, destination: Path) -> None:
        self.urls.append(url)
        destination.write_bytes(self.contents[url.rsplit("/", 1)[1]])


def test_every_file_is_downloaded_from_the_pinned_revision(tmp_path: Path) -> None:
    download = FakeDownload(CONTENTS)

    folder = fetch_model(pinned(CONTENTS), tmp_path, download)

    assert {path.name: path.read_bytes() for path in folder.iterdir()} == CONTENTS
    assert download.urls == [
        f"https://huggingface.co/example/model/resolve/{'0' * 40}/{name}" for name in sorted(CONTENTS)
    ]


def test_files_already_verified_are_not_downloaded_again(tmp_path: Path) -> None:
    fetch_model(pinned(CONTENTS), tmp_path, FakeDownload(CONTENTS))
    download = FakeDownload(CONTENTS)

    fetch_model(pinned(CONTENTS), tmp_path, download)

    assert download.urls == []


@pytest.mark.parametrize("tampered", sorted(CONTENTS))
def test_a_file_with_another_hash_is_refused_and_not_kept(tmp_path: Path, tampered: str) -> None:
    download = FakeDownload({**CONTENTS, tampered: b"tampered"})

    with pytest.raises(ModelIntegrityError, match=tampered):
        fetch_model(pinned(CONTENTS), tmp_path, download)

    assert not list(tmp_path.rglob(tampered))
    assert not list(tmp_path.rglob("*.part"))


def test_a_file_changed_on_disk_after_the_download_is_fetched_again(tmp_path: Path) -> None:
    folder = fetch_model(pinned(CONTENTS), tmp_path, FakeDownload(CONTENTS))
    (folder / "model.safetensors").write_bytes(b"changed")
    download = FakeDownload(CONTENTS)

    fetch_model(pinned(CONTENTS), tmp_path, download)

    assert (folder / "model.safetensors").read_bytes() == b"weights"
    assert len(download.urls) == 1


def test_checksums_are_read_in_the_format_of_sha256sum(tmp_path: Path) -> None:
    listing = tmp_path / "model.sha256"
    listing.write_bytes(f"{'a' * 64}  config.json\r\n{'b' * 64}  model.safetensors\n\n".encode())

    assert read_checksums(listing) == {"config.json": "a" * 64, "model.safetensors": "b" * 64}


def test_the_pinned_model_lists_a_hash_for_the_weights_and_every_other_file() -> None:
    assert len(SIGLIP2_BASE_256.hashes) == 7
    assert SIGLIP2_BASE_256.hashes["model.safetensors"].startswith("6125cacc")
    assert all(len(digest) == 64 for digest in SIGLIP2_BASE_256.hashes.values())
