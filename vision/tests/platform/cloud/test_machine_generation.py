import shutil
import subprocess
from pathlib import Path

import pytest

MACHINE = Path(__file__).resolve().parents[4] / "infra" / "machine"
BASH = shutil.which("bash")
SESSION_MAX_MINUTES = 105
PREPARATION_MINUTES = 10
FAKE_DOCKER = """#!/bin/bash
[ "$1" = "run" ] || { echo "$*" >> "$WORK/docker.txt"; exit 0; }
while [ "$1" != "--run" ]; do shift; done
item="$2"
folder="$WORK/results/scenarios/$item"
[ "$item" = "samples" ] && folder="$WORK/results/samples"
[ "$item" = "paint" ] && folder="$WORK/results/paint"
mkdir -p "$folder"
echo video > "$folder/video.webm"
[ "$item" = "samples" ] && mkdir -p "$folder/scouting" && echo photo > "$folder/scouting/photo.png"
[ "$item" = "$FAILING_ITEM" ] && exit "$FAILING_CODE"
[ "$item" = "$HANGING_ITEM" ] && exec sleep 30
echo '{}' > "$folder/report.json"
"""
FAKE_UPLOAD = """#!/bin/bash
case "$2" in *"$FAILING_UPLOAD") exit 1 ;; esac
echo "$2" >> "$WORK/uploads.txt"
"""
HARNESS = """
. "$MACHINE/probes.sh"
. "$MACHINE/generation.sh"
results="$WORK/results"
logs="$WORK/logs"
status=ok
RUNNER_IMAGE=runner
mkdir -p "$results" "$logs"
publish() { :; }
run_items "$ITEMS"
echo "status=$status" > "$WORK/status.txt"
"""

pytestmark = pytest.mark.skipif(BASH is None, reason="bash is not available")


def run_bash(script: str, work: Path, environment: dict[str, str]) -> subprocess.CompletedProcess[str]:
    binaries = work / "bin"
    binaries.mkdir(exist_ok=True)
    (binaries / "docker").write_bytes(FAKE_DOCKER.encode())
    (binaries / "upload").write_bytes(FAKE_UPLOAD.encode())
    (binaries / "upload").chmod(0o755)
    (binaries / "docker").chmod(0o755)
    values = {
        "PATH": f"{binaries.as_posix()}:/usr/bin:/bin",
        "WORK": work.as_posix(),
        "MACHINE": MACHINE.as_posix(),
        "ARGOS_UPLOAD": (binaries / "upload").as_posix(),
        "HANGING_ITEM": "none",
        "FAILING_ITEM": "none",
        "FAILING_CODE": "1",
        "FAILING_UPLOAD": "nothing",
        **environment,
    }
    assert BASH is not None
    return subprocess.run([BASH, "-c", script], env=values, capture_output=True, text=True, timeout=90, check=False)


def uploads(work: Path) -> list[str]:
    return (work / "uploads.txt").read_text().split()


def test_each_item_is_published_when_it_ends_with_its_report_last(tmp_path: Path) -> None:
    result = run_bash(HARNESS, tmp_path, {"ITEMS": "val01,val02"})

    assert result.returncode == 0, result.stderr
    assert uploads(tmp_path) == [
        "results/scenarios/val01/video.webm",
        "results/scenarios/val01/report.json",
        "results/scenarios/val02/video.webm",
        "results/scenarios/val02/report.json",
    ]
    assert (tmp_path / "status.txt").read_text().strip() == "status=ok"


def test_the_log_of_each_item_says_how_long_it_ran_and_was_published(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "val01"})

    log = (tmp_path / "logs" / "val01.log").read_text()
    assert "item val01 ran for " in log
    assert "item val01 ran and was published in " in log


def test_the_limits_of_the_session_that_records_the_samples_fit_with_the_preparation(tmp_path: Path) -> None:
    script = """
. "$MACHINE/probes.sh"
. "$MACHINE/generation.sh"
for item in val01 val03 samples paint; do generation_limit_seconds "$item"; done
"""

    result = run_bash(script, tmp_path, {})

    seconds = [int(line) for line in result.stdout.split()]
    assert seconds == [1500, 1500, 1800, 600]
    assert sum(seconds) / 60 <= SESSION_MAX_MINUTES - PREPARATION_MINUTES


def test_a_session_cut_during_the_second_item_has_already_published_the_first(tmp_path: Path) -> None:
    environment = {"ITEMS": "val01,val02,val03", "HANGING_ITEM": "val02", "ARGOS_PROBE_LIMIT_SECONDS": "2"}

    run_bash(HARNESS, tmp_path, environment)

    published = uploads(tmp_path)
    assert "results/scenarios/val01/report.json" in published
    assert "results/scenarios/val02/report.json" not in published
    assert "results/scenarios/val03/report.json" in published
    assert "stopped by its time limit" in (tmp_path / "logs" / "val02.log").read_text()
    assert (tmp_path / "status.txt").read_text().strip() == "status=failed"


def test_the_report_is_not_published_when_another_file_of_the_item_did_not_arrive(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "val01", "FAILING_UPLOAD": "video.webm"})

    assert not (tmp_path / "uploads.txt").exists()
    assert (tmp_path / "status.txt").read_text().strip() == "status=failed"


def test_the_samples_have_their_own_folder(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "samples"})

    assert "results/samples/report.json" in uploads(tmp_path)
    assert "results/samples/scouting/photo.png" in uploads(tmp_path)


@pytest.mark.parametrize(
    ("run", "needed"),
    [("none", False), ("smoke,t03", False), ("t01", True), ("samples,val01", True), ("t03,eval01", True)],
)
def test_ffmpeg_is_fetched_only_for_the_video_probe_and_for_generation(tmp_path: Path, run: str, needed: bool) -> None:
    script = '. "$MACHINE/probes.sh"; . "$MACHINE/generation.sh"; needs_ffmpeg "$ITEMS"'

    result = run_bash(script, tmp_path, {"ITEMS": run})

    assert (result.returncode == 0) is needed


def restarts(work: Path) -> int:
    calls = (work / "docker.txt").read_text().splitlines()
    return calls.count("restart carla")


def test_an_item_that_fails_restarts_the_simulator_and_the_next_ones_still_run(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "val01,val02", "FAILING_ITEM": "val01"})

    assert restarts(tmp_path) == 1
    assert "results/scenarios/val01/video.webm" in uploads(tmp_path)
    assert "results/scenarios/val02/report.json" in uploads(tmp_path)
    assert (tmp_path / "status.txt").read_text().strip() == "status=failed"


def test_a_rejected_item_marks_the_session_but_leaves_the_simulator_running(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "val01,val02", "FAILING_ITEM": "val01", "FAILING_CODE": "2"})

    assert not (tmp_path / "docker.txt").exists() or restarts(tmp_path) == 0
    assert (tmp_path / "status.txt").read_text().strip() == "status=failed"


def test_items_that_end_well_leave_the_simulator_running(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "val01,val02"})

    assert restarts(tmp_path) == 0


def test_the_paint_calibration_has_its_own_folder(tmp_path: Path) -> None:
    run_bash(HARNESS, tmp_path, {"ITEMS": "paint"})

    assert "results/paint/report.json" in uploads(tmp_path)
