import os
import sys
import tarfile
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from argos.platform.downloads import Fetch, IntegrityError, download, fetch_pinned, matches

TOOLS_FOLDER = "tools"
EXECUTABLE_MODE = 0o755
FFMPEG_RELEASE = "https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/autobuild-2026-11-30-12-45"
BUF_RELEASE = "https://github.com/bufbuild/buf/releases/download/v1.76.0"


class ToolError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class PinnedProgram:
    path_in_archive: str
    sha256: str


@dataclass(frozen=True, slots=True)
class PinnedTool:
    name: str
    url: str
    sha256: str
    members: Mapping[str, PinnedProgram]


def ffmpeg_tool(platform: str = sys.platform) -> PinnedTool:
    if platform == "win32":
        name = "ffmpeg-n8.1.3-1018-g945159fc5b-win64-lgpl-8.1.zip"
        sha256 = "a38f0e8a61686838186ac51e7b81afe3e23a5950b5e9346b38114689da8e02bc"
        members = {
            "ffmpeg.exe": PinnedProgram(
                "bin/ffmpeg.exe", "41053d0001dd78ea4858dfe90e8458bdefda1eab0a7a57797b8079b30b5cbdbf"
            ),
            "ffprobe.exe": PinnedProgram(
                "bin/ffprobe.exe", "6ffda21c011eebe768a70e8333a31ec9671b6b10b192e824dab3e82499a8ca37"
            ),
        }
    elif platform == "linux":
        name = "ffmpeg-n8.1.3-1018-g945159fc5b-linux64-lgpl-8.1.tar.xz"
        sha256 = "254dbd9798cfd2248168239121a3385f06c6d41919051ebe11a5317c2ac2af5e"
        members = {
            "ffmpeg": PinnedProgram("bin/ffmpeg", "8cb743b0dcd5f1d970b7a30d38dd266102675fd6ec4b979ef3df055bb2faa7ee"),
            "ffprobe": PinnedProgram("bin/ffprobe", "5d3447ca8036a76cc8ce1f967cda85f5fd86b66251160abba587fee7eaa41ed2"),
        }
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


def program_hashes(tool: PinnedTool) -> Mapping[str, str]:
    if not tool.members:
        return {tool.name: tool.sha256}
    return {name: program.sha256 for name, program in tool.members.items()}


def fetch_tool(tool: PinnedTool, data_dir: Path, fetch: Fetch = download) -> Mapping[str, Path]:
    folder = tool_folder(tool, data_dir)
    if is_fetched(tool, folder):
        return require_tool(tool, data_dir)
    if not tool.members:
        make_executable(fetch_pinned(tool.url, folder / tool.name, tool.sha256, fetch))
        return require_tool(tool, data_dir)
    archive = fetch_pinned(tool.url, folder.parent / tool.name, tool.sha256, fetch)
    folder.mkdir(parents=True, exist_ok=True)
    for name, program in sorted(tool.members.items()):
        extract(archive, program.path_in_archive, folder / name)
    archive.unlink()
    return require_tool(tool, data_dir)


def require_tool(tool: PinnedTool, data_dir: Path) -> Mapping[str, Path]:
    folder = tool_folder(tool, data_dir)
    if not is_fetched(tool, folder):
        raise ToolError(f"{tool.name} is not here yet, run: argos tools fetch")
    paths: dict[str, Path] = {}
    for name, sha256 in program_hashes(tool).items():
        paths[name] = folder / name
        if not matches(paths[name], sha256):
            raise IntegrityError(f"{name} does not have the pinned hash, so it was not used")
    return paths


def is_fetched(tool: PinnedTool, folder: Path) -> bool:
    return all((folder / name).is_file() for name in program_hashes(tool))


def make_executable(program: Path) -> None:
    if os.name != "nt":
        program.chmod(EXECUTABLE_MODE)


def extract(archive: Path, suffix: str, destination: Path) -> None:
    content = zip_member(archive, suffix) if archive.suffix == ".zip" else tar_member(archive, suffix)
    if content is None:
        raise ToolError(f"the archive does not have {suffix}")
    destination.write_bytes(content)
    make_executable(destination)


def zip_member(archive: Path, suffix: str) -> bytes | None:
    with zipfile.ZipFile(archive) as opened:
        found = [name for name in opened.namelist() if name.endswith(f"/{suffix}")]
        return opened.read(found[0]) if len(found) == 1 else None


def tar_member(archive: Path, suffix: str) -> bytes | None:
    with tarfile.open(archive, "r:xz") as opened:
        found = [member for member in opened.getmembers() if member.isfile() and member.name.endswith(f"/{suffix}")]
        stream = opened.extractfile(found[0]) if len(found) == 1 else None
        return stream.read() if stream is not None else None
