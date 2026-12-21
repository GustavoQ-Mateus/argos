import hashlib
import io
import tarfile
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from argos.platform.downloads import IntegrityError
from argos.platform.tools import PinnedProgram, PinnedTool, ToolError, buf_tool, fetch_tool, ffmpeg_tool, require_tool

PROGRAM = b"pretend program"
PROBE = b"pretend probe"


def zip_archive(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def tar_archive(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:xz") as archive:
        for name, content in files.items():
            information = tarfile.TarInfo(name)
            information.size = len(content)
            archive.addfile(information, io.BytesIO(content))
    return buffer.getvalue()


def serving(content: bytes) -> Callable[[str, Path], None]:
    def fetch(_url: str, destination: Path) -> None:
        destination.write_bytes(content)

    return fetch


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def pinned(content: bytes, name: str, members: dict[str, PinnedProgram]) -> PinnedTool:
    return PinnedTool(name, f"https://example.test/{name}", digest(content), members)


MEMBERS = {
    "ffmpeg": PinnedProgram("bin/ffmpeg", digest(PROGRAM)),
    "ffprobe": PinnedProgram("bin/ffprobe", digest(PROBE)),
}
FILES = {"build/bin/ffmpeg": PROGRAM, "build/bin/ffprobe": PROBE, "build/doc/readme": b"text"}


@pytest.mark.parametrize(
    ("archive", "name"), [(zip_archive(FILES), "tool.zip"), (tar_archive(FILES), "tool.tar.xz")], ids=["zip", "tar.xz"]
)
def test_only_the_named_programs_are_taken_out_of_the_archive(tmp_path: Path, archive: bytes, name: str) -> None:
    paths = fetch_tool(pinned(archive, name, MEMBERS), tmp_path, serving(archive))

    assert paths["ffmpeg"].read_bytes() == PROGRAM
    assert paths["ffprobe"].read_bytes() == PROBE
    assert sorted(path.name for path in paths["ffmpeg"].parent.iterdir()) == ["ffmpeg", "ffprobe"]


def test_an_archive_with_another_hash_is_refused_and_removed(tmp_path: Path) -> None:
    tool = pinned(zip_archive(FILES), "tool.zip", MEMBERS)

    with pytest.raises(IntegrityError, match="pinned hash"):
        fetch_tool(tool, tmp_path, serving(zip_archive({"build/bin/ffmpeg": b"other"})))

    assert not list(tmp_path.rglob("*.zip*"))


def test_an_archive_without_a_named_program_is_refused(tmp_path: Path) -> None:
    archive = zip_archive({"build/bin/ffmpeg": PROGRAM})

    with pytest.raises(ToolError, match="ffprobe"):
        fetch_tool(pinned(archive, "tool.zip", MEMBERS), tmp_path, serving(archive))


def test_a_single_file_tool_is_kept_as_it_was_downloaded(tmp_path: Path) -> None:
    tool = pinned(PROGRAM, "buf.exe", {})

    paths = fetch_tool(tool, tmp_path, serving(PROGRAM))

    assert paths["buf.exe"].read_bytes() == PROGRAM


def test_a_tool_already_fetched_is_not_downloaded_again(tmp_path: Path) -> None:
    archive = zip_archive(FILES)
    tool = pinned(archive, "tool.zip", MEMBERS)
    fetch_tool(tool, tmp_path, serving(archive))

    def refuse(_url: str, _destination: Path) -> None:
        raise AssertionError("downloaded again")

    assert fetch_tool(tool, tmp_path, refuse)["ffmpeg"].read_bytes() == PROGRAM


def test_a_program_changed_after_the_download_is_refused(tmp_path: Path) -> None:
    archive = zip_archive(FILES)
    tool = pinned(archive, "tool.zip", MEMBERS)
    paths = fetch_tool(tool, tmp_path, serving(archive))
    paths["ffmpeg"].write_bytes(b"replaced")
    (paths["ffmpeg"].parent / "programs.sha256").write_text(f"{digest(b'replaced')}  ffmpeg\n", encoding="utf-8")

    with pytest.raises(IntegrityError, match="ffmpeg"):
        require_tool(tool, tmp_path)


def test_a_program_in_the_archive_with_another_hash_is_not_used(tmp_path: Path) -> None:
    archive = zip_archive({**FILES, "build/bin/ffmpeg": b"another program"})

    with pytest.raises(IntegrityError, match="ffmpeg"):
        fetch_tool(pinned(archive, "tool.zip", MEMBERS), tmp_path, serving(archive))


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_every_program_has_a_hash_fixed_in_the_code(platform: str) -> None:
    programs = ffmpeg_tool(platform).members.values()

    assert len(programs) == 2
    assert all(len(program.sha256) == 64 for program in programs)
    assert len(buf_tool(platform).sha256) == 64


def test_a_tool_never_fetched_says_which_command_fetches_it(tmp_path: Path) -> None:
    with pytest.raises(ToolError, match="argos tools fetch"):
        require_tool(pinned(PROGRAM, "buf.exe", {}), tmp_path)
