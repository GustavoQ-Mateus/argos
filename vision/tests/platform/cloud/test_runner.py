import _thread
import sys
import threading
import time
from pathlib import Path

import pytest

from argos.platform.cloud.errors import CloudError
from argos.platform.cloud.runner import SubprocessRunner

GRANDCHILD = """
import pathlib, signal, sys, time
beats = pathlib.Path(sys.argv[1])
if sys.argv[2] == "stubborn":
    for name in ("SIGINT", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), signal.SIG_IGN)
for _ in range(600):
    with beats.open("a") as file:
        file.write(".")
    time.sleep(0.1)
"""
PARENT = """
import pathlib, signal, subprocess, sys, time
beats, stopped, behaviour = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
interrupt = getattr(signal, "SIGBREAK", signal.SIGINT)

def stop_politely(*_):
    stopped.write_text("asked to stop")
    sys.exit(0)

signal.signal(interrupt, stop_politely if behaviour == "polite" else signal.SIG_IGN)
subprocess.Popen([sys.executable, "-c", sys.argv[4], str(beats), behaviour])
while not beats.exists():
    time.sleep(0.05)
print("working in the first zone", flush=True)
while True:
    time.sleep(0.1)
"""
NOISY = """
import sys, time
print("working in the first zone", flush=True)
print("a warning about the provider", file=sys.stderr, flush=True)
time.sleep(60)
"""


def parent_command(tmp_path: Path, behaviour: str) -> tuple[list[str], Path, Path]:
    beats, stopped = tmp_path / "beats", tmp_path / "stopped"
    return [sys.executable, "-c", PARENT, str(beats), str(stopped), behaviour, GRANDCHILD], beats, stopped


def run_the_parent(tmp_path: Path, behaviour: str) -> tuple[CloudError, Path, Path]:
    command, beats, stopped = parent_command(tmp_path, behaviour)

    with pytest.raises(CloudError) as error:
        SubprocessRunner(stop_grace_seconds=2.0).run(command, 3)

    return error.value, beats, stopped


def still_beating(beats: Path) -> bool:
    time.sleep(0.5)
    before = beats.stat().st_size
    time.sleep(1.0)
    return beats.stat().st_size != before


@pytest.mark.parametrize("behaviour", ["polite", "stubborn"])
def test_a_program_over_its_time_is_stopped_together_with_everything_it_started(tmp_path: Path, behaviour: str) -> None:
    error, beats, _ = run_the_parent(tmp_path, behaviour)

    assert error.code == "tool_timeout"
    assert "working in the first zone" in error.message
    assert beats.stat().st_size > 0
    assert not still_beating(beats)


def test_a_program_over_its_time_reports_what_it_printed_even_when_it_also_wrote_errors() -> None:
    with pytest.raises(CloudError) as error:
        SubprocessRunner(stop_grace_seconds=2.0).run([sys.executable, "-c", NOISY], 3)

    assert "working in the first zone" in error.value.message
    assert "a warning about the provider" in error.value.message


def test_a_program_over_its_time_is_asked_to_stop_before_being_killed(tmp_path: Path) -> None:
    _, _, stopped = run_the_parent(tmp_path, "polite")

    assert stopped.read_text() == "asked to stop"


def test_interrupting_the_command_stops_the_program_before_giving_control_back(tmp_path: Path) -> None:
    command, beats, stopped = parent_command(tmp_path, "polite")
    interrupt = threading.Timer(2.0, _thread.interrupt_main)
    interrupt.start()

    with pytest.raises(KeyboardInterrupt):
        SubprocessRunner(stop_grace_seconds=2.0).run(command, 60)

    assert stopped.read_text() == "asked to stop"
    assert not still_beating(beats)


def test_a_program_that_ends_in_time_gives_its_exit_code_and_output() -> None:
    result = SubprocessRunner().run([sys.executable, "-c", "import sys; print('done'); sys.exit(3)"], 30)

    assert (result.exit_code, result.stdout.strip()) == (3, "done")
