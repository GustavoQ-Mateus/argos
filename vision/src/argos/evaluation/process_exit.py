import os
import sys
import traceback
from collections.abc import Callable, Sequence
from typing import NoReturn


def exit_without_teardown(code: int) -> NoReturn:
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)


def run_and_exit(arguments: Sequence[str], entry: Callable[..., int]) -> NoReturn:
    try:
        code = entry(arguments, finish=exit_without_teardown)
    except Exception:
        traceback.print_exc()
        exit_without_teardown(1)
    exit_without_teardown(code)
