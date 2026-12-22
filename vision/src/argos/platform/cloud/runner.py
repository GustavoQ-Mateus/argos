import os
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.process_tree import NEW_GROUP, ProcessTree

STOP_GRACE_SECONDS = 120.0
WAIT_SLICE_SECONDS = 1.0
DRAIN_SECONDS = 30.0
OUTPUT_TAIL_CHARACTERS = 2000


@dataclass(frozen=True, slots=True)
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    def run(
        self, arguments: Sequence[str], timeout_seconds: int, environment: Mapping[str, str] | None = None
    ) -> CommandResult: ...


def wait_for(process: subprocess.Popen[str], timeout_seconds: float) -> tuple[str, str] | None:
    deadline = time.monotonic() + timeout_seconds
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            return process.communicate(timeout=min(remaining, WAIT_SLICE_SECONDS))
        except subprocess.TimeoutExpired:
            continue
    return None


def stop(process: subprocess.Popen[str], tree: ProcessTree, grace_seconds: float) -> str:
    output = None
    try:
        tree.ask_to_stop()
        output = wait_for(process, grace_seconds)
    finally:
        tree.kill()
    output = output or wait_for(process, DRAIN_SECONDS)
    if output is None:
        return ""
    return "\n".join(tail for text in output if (tail := text.strip()[-OUTPUT_TAIL_CHARACTERS:]))


class SubprocessRunner:
    def __init__(self, stop_grace_seconds: float = STOP_GRACE_SECONDS) -> None:
        self._stop_grace_seconds = stop_grace_seconds

    def run(
        self, arguments: Sequence[str], timeout_seconds: int, environment: Mapping[str, str] | None = None
    ) -> CommandResult:
        program = shutil.which(arguments[0])
        if program is None:
            raise CloudError("tool_missing", f"{arguments[0]} was not found on PATH")
        process = subprocess.Popen(
            [program, *arguments[1:]],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**os.environ, **(environment or {})},
            **NEW_GROUP,
        )
        tree = ProcessTree(process)
        try:
            output = wait_for(process, timeout_seconds)
            if output is None:
                last_output = stop(process, tree, self._stop_grace_seconds)
                raise CloudError(
                    "tool_timeout",
                    f"{arguments[0]} did not finish in {timeout_seconds} seconds and was stopped with everything it "
                    f"started. Last output: {last_output or 'none'}",
                )
        except KeyboardInterrupt:
            stop(process, tree, self._stop_grace_seconds)
            raise
        finally:
            tree.close()
        return CommandResult(process.returncode, *output)
