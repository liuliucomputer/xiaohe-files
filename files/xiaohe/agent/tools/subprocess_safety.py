"""受控子进程执行与取消处理。"""
from __future__ import annotations

import ctypes
import os
import subprocess
import time
from typing import Sequence

from agent.tools.cancellation import is_cancelled


_ENV_ALLOWLIST = {
    "COMSPEC",
    "NUMBER_OF_PROCESSORS",
    "OS",
    "PATH",
    "PATHEXT",
    "PROCESSOR_ARCHITECTURE",
    "PROCESSOR_IDENTIFIER",
    "SYSTEMDRIVE",
    "SYSTEMROOT",
    "TEMP",
    "TMP",
    "WINDIR",
}


class _WindowsJob:
    """Windows Job Object，确保取消时终止整棵子进程树。"""

    def __init__(self) -> None:
        self._handle = None
        if os.name != "nt":
            return
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateJobObjectW.restype = ctypes.c_void_p
        handle = kernel32.CreateJobObjectW(None, None)
        if not handle:
            return

        information = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
        information.BasicLimitInformation.LimitFlags = 0x00002000
        configured = kernel32.SetInformationJobObject(
            ctypes.c_void_p(handle),
            9,
            ctypes.byref(information),
            ctypes.sizeof(information),
        )
        if not configured:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
            return
        self._handle = handle

    def assign(self, proc: subprocess.Popen) -> None:
        """把刚启动的进程加入 Job。"""
        if not self._handle:
            return
        kernel32 = ctypes.windll.kernel32
        assigned = kernel32.AssignProcessToJobObject(
            ctypes.c_void_p(self._handle),
            ctypes.c_void_p(int(proc._handle)),
        )
        if not assigned:
            self.close()

    def terminate(self) -> bool:
        """终止 Job 中全部进程并关闭句柄。"""
        if not self._handle:
            return False
        kernel32 = ctypes.windll.kernel32
        terminated = bool(
            kernel32.TerminateJobObject(
                ctypes.c_void_p(self._handle),
                1,
            )
        )
        self.close()
        return terminated

    def close(self) -> None:
        if self._handle:
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(self._handle))
            self._handle = None


class _IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.c_ulong),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_ulong),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_ulong),
        ("SchedulingClass", ctypes.c_ulong),
    ]


class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", _IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def safe_environment() -> dict[str, str]:
    """构造不包含应用密钥等敏感值的子进程环境。"""
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in _ENV_ALLOWLIST
    }
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    return env


def run_captured(
    args: Sequence[str],
    *,
    timeout_seconds: float,
    max_output: int,
) -> str:
    """运行子进程，支持超时、取消和输出截断。"""
    creationflags = (
        getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if os.name == "nt"
        else 0
    )
    job = _WindowsJob()
    try:
        proc = subprocess.Popen(
            list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=safe_environment(),
            creationflags=creationflags,
        )
    except Exception:
        job.close()
        raise
    job.assign(proc)
    started = time.monotonic()

    while True:
        if is_cancelled():
            _kill(proc, job)
            return "错误：执行已取消。"
        remaining = timeout_seconds - (time.monotonic() - started)
        if remaining <= 0:
            _kill(proc, job)
            return f"错误：执行超时（>{timeout_seconds:g}s）"
        try:
            stdout, stderr = proc.communicate(timeout=min(0.2, remaining))
            break
        except subprocess.TimeoutExpired:
            continue

    job.close()
    output = stdout or ""
    if proc.returncode != 0:
        output += f"\n[退出码 {proc.returncode}] " + (stderr or "")
    if len(output) > max_output:
        output = output[:max_output] + f"\n...(已截断，原 {len(output)} 字)"
    return output.strip() or "(无输出)"


def _kill(proc: subprocess.Popen, job: _WindowsJob) -> None:
    """终止 Job 中整棵进程树，并回收当前子进程句柄。"""
    terminated = job.terminate()
    if not terminated and proc.poll() is None:
        proc.kill()
    try:
        proc.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
