import hashlib
import json
from pathlib import Path

from argos.platform.manifest.model import Manifest
from argos.platform.manifest.store import read_manifest, write_manifest

from .support import HASH_B, manifest_dict, valid_file


def test_hash_of_empty_manifest_matches_the_documented_canonical_form() -> None:
    expected = hashlib.sha256(b'{"files":[],"schema_version":"1.0.0"}').hexdigest()

    assert Manifest.empty().content_hash() == expected


def test_hash_does_not_depend_on_field_order_or_file_order(tmp_path: Path) -> None:
    first = valid_file(path="a.bin")
    second = valid_file(path="b.bin", sha256=HASH_B, scenario="town", seed=1, usage="training")
    reordered_second = dict(reversed(list(second.items())))
    one = tmp_path / "one.json"
    other = tmp_path / "other.json"
    one.write_text(json.dumps(manifest_dict(first, second)), encoding="utf-8")
    other.write_text(
        json.dumps({"files": [reordered_second, dict(reversed(list(first.items())))], "schema_version": "1.0.0"}),
        encoding="utf-8",
    )

    assert read_manifest(one).content_hash() == read_manifest(other).content_hash()


def test_hash_is_the_same_with_windows_and_linux_line_endings(tmp_path: Path) -> None:
    text = json.dumps(manifest_dict(valid_file(), valid_file(path="z.bin")), indent=2)
    linux = tmp_path / "linux.json"
    windows = tmp_path / "windows.json"
    linux.write_bytes(text.encode("utf-8"))
    windows.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))

    assert read_manifest(linux).content_hash() == read_manifest(windows).content_hash()


def test_hash_changes_when_a_file_hash_changes() -> None:
    before = Manifest.model_validate(manifest_dict(valid_file()))
    after = Manifest.model_validate(manifest_dict(valid_file(sha256=HASH_B)))

    assert before.content_hash() != after.content_hash()


def test_written_manifest_is_readable_stable_and_uses_linux_line_endings(tmp_path: Path) -> None:
    manifest = Manifest.model_validate(manifest_dict(valid_file(path="b.bin"), valid_file(path="a.bin")))
    path = tmp_path / "manifest.json"

    write_manifest(manifest, path)

    raw = path.read_bytes()
    assert b"\r" not in raw
    assert raw.endswith(b"\n")
    assert [entry.path for entry in read_manifest(path).files] == ["a.bin", "b.bin"]
    assert read_manifest(path).content_hash() == manifest.content_hash()
