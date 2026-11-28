"""Python/PowerShell 安全分级与执行工具的单元测试。"""
import ctypes
import os
import signal
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from agent.tools import code_safety, powershell_safety
from agent.tools import execute_python, execute_powershell
from agent.tools.cancellation import use_cancel_checker
from agent.tools.subprocess_safety import run_captured


def _process_is_alive(pid: int) -> bool:
    """在 Windows 上检查指定 PID 是否仍存活。"""
    if os.name != "nt":
        return False
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenProcess.restype = ctypes.c_void_p
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    try:
        exit_code = ctypes.c_ulong()
        kernel32.GetExitCodeProcess.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_ulong),
        ]
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return False
        return exit_code.value == 259
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(handle))


class TestCodeSafety(unittest.TestCase):
    def test_safe_code(self):
        self.assertEqual(code_safety.check_code_safety("print(1+1)"), "safe")

    def test_dangerous_subprocess(self):
        self.assertEqual(
            code_safety.check_code_safety("import subprocess; subprocess.run('x')"),
            "dangerous",
        )

    def test_dangerous_os_system(self):
        self.assertEqual(
            code_safety.check_code_safety("os.system('del x')"), "dangerous"
        )

    def test_dangerous_eval(self):
        self.assertEqual(
            code_safety.check_code_safety("eval('1+1')"), "dangerous"
        )


class TestPowershellSafety(unittest.TestCase):
    def test_safe_get_process(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk("Get-Process"),
            "safe",
        )

    def test_dangerous_remove_item(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk("Remove-Item test.txt"),
            "dangerous",
        )

    def test_pathlib_delete_is_dangerous(self):
        self.assertEqual(
            code_safety.check_code_safety(
                "from pathlib import Path\nPath('x').unlink()"
            ),
            "dangerous",
        )

    def test_environment_access_is_dangerous(self):
        self.assertEqual(
            code_safety.check_code_safety(
                "import os\nprint(dict(os.environ))"
            ),
            "dangerous",
        )

    def test_unknown_import_is_dangerous(self):
        self.assertEqual(
            code_safety.check_code_safety("import httpx\nprint(1)"),
            "dangerous",
        )

    def test_forbidden_format(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk("Format-Volume C:"),
            "forbidden",
        )

    def test_forbidden_shutdown(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk("shutdown /s"),
            "forbidden",
        )

    def test_dotnet_delete_is_dangerous(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk(
                "[System.IO.File]::Delete('x')"
            ),
            "dangerous",
        )

    def test_dynamic_invocation_is_dangerous(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk(
                "Get-ChildItem | Invoke-Expression"
            ),
            "dangerous",
        )

    def test_unknown_command_is_dangerous(self):
        self.assertEqual(
            powershell_safety.classify_powershell_risk("Some-Unknown-Cmdlet"),
            "dangerous",
        )


class TestExecutePythonConfirmation(unittest.TestCase):
    def test_needs_confirmation_safe(self):
        self.assertFalse(execute_python.needs_confirmation({"code": "print(1)"}))

    def test_needs_confirmation_dangerous(self):
        self.assertTrue(
            execute_python.needs_confirmation(
                {"code": "import subprocess; subprocess.run('x')"}
            )
        )

    def test_run_safe_code(self):
        result = execute_python.run("print('hello')")
        self.assertIn("hello", result)

    def test_run_does_not_inherit_secrets(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "must-not-leak"}):
            result = execute_python.run(
                "import os; print(os.environ.get('DEEPSEEK_API_KEY', 'MISSING'))"
            )
        self.assertIn("MISSING", result)
        self.assertNotIn("must-not-leak", result)

    def test_running_process_can_be_cancelled(self):
        started = time.monotonic()
        with use_cancel_checker(
            lambda: time.monotonic() - started > 0.2
        ):
            result = run_captured(
                [sys.executable, "-c", "import time; time.sleep(5)"],
                timeout_seconds=5,
                max_output=100,
            )
        self.assertIn("已取消", result)
        self.assertLess(time.monotonic() - started, 3)

    @unittest.skipUnless(os.name == "nt", "仅验证 Windows 进程树")
    def test_running_process_tree_can_be_cancelled(self):
        with tempfile.TemporaryDirectory() as tempdir:
            pid_path = os.path.join(tempdir, "child.pid")
            code = (
                "import pathlib, subprocess, sys, time\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(30)'])\n"
                f"pathlib.Path({pid_path!r}).write_text("
                "str(child.pid), encoding='ascii')\n"
                "time.sleep(30)\n"
            )
            child_pid = None
            try:
                with use_cancel_checker(
                    lambda: os.path.exists(pid_path)
                ):
                    result = run_captured(
                        [sys.executable, "-c", code],
                        timeout_seconds=10,
                        max_output=100,
                    )
                self.assertIn("已取消", result)
                with open(pid_path, encoding="ascii") as f:
                    child_pid = int(f.read())

                deadline = time.monotonic() + 2
                while _process_is_alive(child_pid) and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertFalse(_process_is_alive(child_pid))
            finally:
                if child_pid and _process_is_alive(child_pid):
                    os.kill(child_pid, signal.SIGTERM)


class TestExecutePowershellConfirmation(unittest.TestCase):
    def test_safe_command_no_confirmation(self):
        self.assertFalse(
            execute_powershell.needs_confirmation({"command": "Get-Date"})
        )

    def test_dangerous_command_confirmation(self):
        self.assertTrue(
            execute_powershell.needs_confirmation({"command": "Remove-Item a.txt"})
        )

    def test_forbidden_command(self):
        self.assertTrue(
            execute_powershell.is_forbidden({"command": "Format-Volume C:"})
        )


if __name__ == "__main__":
    unittest.main()
