import subprocess
import sys
from pathlib import Path

EXIT_CODE = 3
HANGING_THREAD = (
    "import threading, time\n"
    "threading.Thread(target=time.sleep, args=(120,)).start()\n"
    "from argos.evaluation.probe.run import exit_without_teardown\n"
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
