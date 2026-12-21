import os
import sys
import tarfile
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from argos.platform.downloads import Fetch, IntegrityError, download, fetch_pinned
from argos.platform.manifest.service import hash_file

TOOLS_FOLDER = "tools"
PROGRAM_HASHES = "programs.sha256"
EXECUTABLE_MODE = 0o755
FFMPEG_RELEASE = "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45"
BUF_RELEASE = "https://github.com/bufbuild/buf/releases/download/v1.76.0"


class ToolError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PinnedTool:
    name: str
    url: str
    sha256: str
    members: Mapping[str, str]


def ffmpeg_tool(platform: str = sys.platform) -> PinnedTool:
    if platform == "win32":
        name = "ffmpeg-n8.1.3-1018-g945159fc5b-win64-lgpl-8.1.zip"
        sha256 = "a38f0e8a61686838186ac51e7b81afe3e23a5950b5e9346b38114689da8e02bc"
        members = {"ffmpeg.exe": "bin/ffmpeg.exe", "ffprobe.exe": "bin/ffprobe.exe"}
    elif platform == "linux":
        name = "ffmpeg-n8.1.3-1018-g945159fc5b-linux64-lgpl-8.1.tar.xz"
        sha256 = "254dbd9798cfd2248168239121a3385f06c6d41919051ebe11a5317c2ac2af5e"
        members = {"ffmpeg": "bin/ffmpeg", "ffprobe": "bin/ffprobe"}
    else:
        raise ToolError(f"there is no pinned FFmpeg build for {platform}")
    return PinnedTool(name, f"{FFMPEG_RELEASE}/{name}", sha256, members)


def buf_tool(platform: str = sys.platform) -> PinnedTool:
    if platform == "win32":
        name = "buf-Windows-x86_64.exe"
        sha256 = "afa9d3ec29d0cfe48b6e93470b77391fe2416c24ed6428a39840fe55f1361a74"
    elif platform == "linux":
        name = "buf-Linux-x86_64"
        sha256 = "a5207dc47826c273d84ce310b803e802c44d5de7d00e999ab3f240905696a0b8"
    else:
        raise ToolError(f"there is no pinned Buf build for {platform}")
    return PinnedTool(name, f"{BUF_RELEASE}/{name}", sha256, {})


def tool_folder(tool: PinnedTool, data_dir: Path) -> Path:
    return data_dir / TOOLS_FOLDER / tool.name.removesuffix(".zip").removesuffix(".tar.xz").removesuffix(".exe")


def program_names(tool: PinnedTool) -> list[str]:
    return sorted(tool.members) or [tool.name]


def fetch_tool(tool: PinnedTool, data_dir: Path, fetch: Fetch = download) -> Mapping[str, Path]:
    folder = tool_folder(tool, data_dir)
    if is_fetched(tool, folder):
        return require_tool(tool, data_dir)
    if not tool.members:
        program = fetch_pinned(tool.url, folder / tool.name, tool.sha256, fetch)
        make_executable(program)
        record_hashes(folder, [program])
        return {tool.name: program}
    archive = fetch_pinned(tool.url, folder.parent / tool.name, tool.sha256, fetch)
    folder.mkdir(parents=True, exist_ok=True)
    programs = [extract(archive, suffix, folder / name) for name, suffix in sorted(tool.members.items())]
    record_hashes(folder, programs)
    archive.unlink()
    return {program.name: program for program in programs}


def require_tool(tool: PinnedTool, data_dir: Path) -> Mapping[str, Path]:
    folder = tool_folder(tool, data_dir)
    if not is_fetched(tool, folder):
        raise ToolError(f"{tool.name} is not here yet, run: argos tools fetch")
    expected = recorded_hashes(folder)
    paths = {name: folder / name for name in program_names(tool)}
    for name, path in paths.items():
        if hash_file(path) != expected.get(name):
            raise IntegrityError(f"{name} changed after it was downloaded, so it was not used")
    return paths


def is_fetched(tool: PinnedTool, folder: Path) -> bool:
    return (folder / PROGRAM_HASHES).is_file() and all((folder / name).is_file() for name in program_names(tool))


def recorded_hashes(folder: Path) -> Mapping[str, str]:
    lines = (folder / PROGRAM_HASHES).read_text(encoding="utf-8").split("\n")
    return {name: digest for digest, name in (line.split() for line in lines if line.strip())}


def record_hashes(folder: Path, programs: list[Path]) -> None:
    text = "".join(f"{hash_file(program)}  {program.name}\n" for program in programs)
    (folder / PROGRAM_HASHES).write_text(text, encoding="utf-8")


def make_executable(program: Path) -> None:
    if os.name != "nt":
        program.chmod(EXECUTABLE_MODE)


def extract(archive: Path, suffix: str, destination: Path) -> Path:
    content = zip_member(archive, suffix) if archive.suffix == ".zip" else tar_member(archive, suffix)
    if content is None:
        raise ToolError(f"the archive does not have {suffix}")
    destination.write_bytes(content)
    make_executable(destination)
    return destination


def zip_member(archive: Path, suffix: str) -> bytes | None:
    with zipfile.ZipFile(archive) as opened:
        found = [name for name in opened.namelist() if name.endswith(f"/{suffix}")]
        return opened.read(found[0]) if len(found) == 1 else None


def tar_member(archive: Path, suffix: str) -> bytes | None:
    with tarfile.open(archive, "r:xz") as opened:
        found = [member for member in opened.getmembers() if member.isfile() and member.name.endswith(f"/{suffix}")]
        stream = opened.extractfile(found[0]) if len(found) == 1 else None
        return stream.read() if stream is not None else None
