import shutil
import subprocess
from pathlib import Path

import pytest

PROBES_SCRIPT = Path(__file__).resolve().parents[4] / "infra" / "machine" / "probes.sh"
BASH = shutil.which("bash")
SESSION_MAX_MINUTES = 105
PREPARATION_MINUTES = 10
FAKE_DOCKER = """#!/bin/bash
echo "$*" >> "$DOCKER_CALLS"
[ "$1" = "run" ] || exit 0
while [ "$1" != "--test" ]; do shift; done
test_name="$2"
[ "$test_name" = "$HANGING_TEST" ] && exec sleep 30
echo "output of $test_name"
"""
HARNESS = """
. "$PROBES_SCRIPT"
results="$WORK/results"
logs="$WORK/logs"
status=ok
RUNNER_IMAGE=runner
mkdir -p "$results" "$logs"
publish() { echo "publish $2" >> "$WORK/publish.txt"; }
run_probes "$TESTS"
echo "status=$status" > "$WORK/status.txt"
"""

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not available")


def run_bash(script: str, work: Path, environment: dict[str, str]) -> subprocess.CompletedProcess[str]:
    binaries = work / "bin"
    binaries.mkdir(exist_ok=True)
    docker = binaries / "docker"
    docker.write_bytes(FAKE_DOCKER.encode())
    docker.chmod(0o755)
    assert BASH is not None
    path = f"{binaries.as_posix()}:/usr/bin:/bin"
    values = {
        "PATH": path,
        "WORK": work.as_posix(),
        "PROBES_SCRIPT": PROBES_SCRIPT.as_posix(),
        "DOCKER_CALLS": (work / "docker.txt").as_posix(),
        **environment,
    }
    return subprocess.run([BASH, "-c", script], env=values, capture_output=True, text=True, timeout=60, check=False)


def test_probe_over_its_limit_is_stopped_logged_and_the_next_probe_runs(tmp_path: Path) -> None:
    environment = {"TESTS": "t03,t04", "HANGING_TEST": "t03", "ARGOS_PROBE_LIMIT_SECONDS": "1"}

    result = run_bash(HARNESS, tmp_path, environment)

    assert result.returncode == 0, result.stderr
    assert "stopped by its time limit" in (tmp_path / "logs" / "t03.log").read_text()
    assert "output of t04" in (tmp_path / "logs" / "t04.log").read_text()
    assert (tmp_path / "status.txt").read_text().strip() == "status=failed"


def test_container_is_removed_after_the_limit_and_logs_are_published_after_each_probe(tmp_path: Path) -> None:
    environment = {"TESTS": "t03,t04", "HANGING_TEST": "t03", "ARGOS_PROBE_LIMIT_SECONDS": "1"}

    run_bash(HARNESS, tmp_path, environment)

    calls = (tmp_path / "docker.txt").read_text().splitlines()
    assert calls[0] == "rm -f probe"
    assert calls[1].startswith("run --name probe")
    assert calls[2] == "rm -f probe"
    assert calls[3] == "rm -f probe"
    assert (tmp_path / "publish.txt").read_text().split() == ["publish", "results", "publish", "logs"] * 2


def test_probes_that_finish_in_time_keep_the_status_ok(tmp_path: Path) -> None:
    environment = {"TESTS": "t03,t04", "HANGING_TEST": "none"}

    run_bash(HARNESS, tmp_path, environment)

    assert (tmp_path / "status.txt").read_text().strip() == "status=ok"


def test_limits_of_the_next_session_fit_inside_the_session_maximum(tmp_path: Path) -> None:
    script = '. "$PROBES_SCRIPT"; for test in t03 t04 t06 t02 t01; do probe_limit_seconds "$test"; done'

    result = run_bash(script, tmp_path, {})

    seconds = [int(line) for line in result.stdout.split()]
    assert seconds == [720, 720, 720, 1200, 1500]
    assert sum(seconds) / 60 <= SESSION_MAX_MINUTES - PREPARATION_MINUTES
