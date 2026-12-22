import os
import signal
import subprocess
import sys
from typing import Any

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    PROCESS_TERMINATE = 0x0001
    PROCESS_SET_QUOTA = 0x0100
    TERMINATED_EXIT_CODE = 1
    NEW_GROUP: dict[str, Any] = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (wintypes.LPVOID, wintypes.LPCWSTR)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)

    class ProcessTree:
        def __init__(self, process: subprocess.Popen[str]) -> None:
            self._process = process
            self._job = kernel.CreateJobObjectW(None, None)
            handle = kernel.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, process.pid)
            if not self._job or not handle or not kernel.AssignProcessToJobObject(self._job, handle):
                process.kill()
                raise OSError(ctypes.get_last_error(), "the program could not be put under control")
            kernel.CloseHandle(handle)

        def ask_to_stop(self) -> None:
            try:
                self._process.send_signal(signal.CTRL_BREAK_EVENT)
            except OSError:
                return

        def kill(self) -> None:
            kernel.TerminateJobObject(self._job, TERMINATED_EXIT_CODE)

        def close(self) -> None:
            kernel.CloseHandle(self._job)

else:
    NEW_GROUP: dict[str, Any] = {"start_new_session": True}

    class ProcessTree:
        def __init__(self, process: subprocess.Popen[str]) -> None:
            self._group = process.pid

        def ask_to_stop(self) -> None:
            self._signal(signal.SIGINT)

        def kill(self) -> None:
            self._signal(signal.SIGKILL)

        def close(self) -> None:
            return

        def _signal(self, number: int) -> None:
            try:
                os.killpg(self._group, number)
            except ProcessLookupError:
                return
