import subprocess
import sys
from pathlib import Path

EXIT_CODE = 3
HANGING_THREAD = (
    "import threading, time\n"
    "threading.Thread(target=time.sleep, args=(120,)).start()\n"
    "from argos.evaluation.process_exit import exit_without_teardown\n"
    "print('report written', flush=True)\n"
    f"exit_without_teardown({EXIT_CODE})\n"
)


def test_probe_process_ends_with_its_code_even_when_a_thread_would_block_the_normal_exit(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-I", "-c", HANGING_THREAD],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == EXIT_CODE
    assert result.stdout.strip() == "report written"


FAILING_ENTRY = (
    "import threading, time\n"
    "threading.Thread(target=time.sleep, args=(120,)).start()\n"
    "from argos.evaluation.probe.run import run_and_exit\n"
    "def failing(arguments, finish):\n"
    "    raise RuntimeError('connection lost')\n"
    "run_and_exit([], failing)\n"
)


def test_probe_process_ends_with_code_one_and_the_traceback_when_the_entry_raises(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-I", "-c", FAILING_ENTRY],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 1
    assert "RuntimeError: connection lost" in result.stderr


VISION_FOLDER = Path(__file__).resolve().parents[2]
BLOCKING_DESTRUCTOR = (
    "import sys, time\n"
    f"sys.path.insert(0, {str(VISION_FOLDER)!r})\n"
    "from tests.evaluation.support import FakeSimulator\n"
    "from argos.evaluation.probe.run import main\nfrom argos.evaluation.process_exit import exit_without_teardown\n"
    "class SlowToDestroy(FakeSimulator):\n"
    "    def __del__(self):\n"
    "        time.sleep(120)\n"
    "main(['--test', 't05', '--host', 'fake', '--output', sys.argv[1]], lambda host: SlowToDestroy(), "
    "lambda executable: None, exit_without_teardown)\n"
)


def test_probe_process_ends_before_the_simulator_client_is_destroyed(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, "-I", "-c", BLOCKING_DESTRUCTOR, str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert (tmp_path / "t05" / "report.json").is_file()
