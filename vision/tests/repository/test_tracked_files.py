import shutil
import subprocess

import pytest

from argos.platform.config import REPOSITORY_ROOT


def git(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(REPOSITORY_ROOT), *arguments], capture_output=True, text=True, check=False)


pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def test_no_file_of_the_data_folder_is_tracked_by_git() -> None:
    result = git("ls-files", "--", "data")

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == ""


def test_the_data_folder_is_ignored_at_any_level() -> None:
    result = git("check-ignore", "--no-index", "data/anything.bin", "vision/data/anything.bin")

    assert result.stdout.split() == ["data/anything.bin", "vision/data/anything.bin"]
