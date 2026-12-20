import os
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from argos.platform.cloud.errors import CloudError


@dataclass(frozen=True, slots=True)
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    def run(
        self, arguments: Sequence[str], timeout_seconds: int, environment: Mapping[str, str] | None = None
    ) -> CommandResult: ...


class SubprocessRunner:
    def run(
        self, arguments: Sequence[str], timeout_seconds: int, environment: Mapping[str, str] | None = None
    ) -> CommandResult:
        program = shutil.which(arguments[0])
        if program is None:
            raise CloudError("tool_missing", f"{arguments[0]} was not found on PATH")
        try:
            completed = subprocess.run(
                [program, *arguments[1:]],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
                env={**os.environ, **(environment or {})},
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise CloudError("tool_timeout", f"{arguments[0]} did not finish in {timeout_seconds} seconds") from None
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)
