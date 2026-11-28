"""agent/tools/execute_python.py：Python 脚本执行工具。"""
from __future__ import annotations

import sys

from agent.tools.code_safety import check_code_safety
from agent.tools.subprocess_safety import run_captured

NAME = "execute_python"
DESCRIPTION = "执行一段 Python 脚本代码，返回输出结果。执行前建议先调用 system_info 了解环境。"
PARAMETERS = {
    "type": "object",
    "properties": {
        "code": {"type": "string", "description": "要执行的 Python 代码"},
    },
    "required": ["code"],
}

TIMEOUT_SECONDS = 10
MAX_OUTPUT = 2000


def needs_confirmation(arguments: dict) -> bool:
    """判断该代码是否属危险操作、执行前需确认。"""
    code = arguments.get("code", "")
    return check_code_safety(code) == "dangerous"


def run(code: str, **_kwargs) -> str:
    """执行 Python 代码并返回输出文本（超时截断）。"""
    try:
        return run_captured(
            [sys.executable, "-c", code],
            timeout_seconds=TIMEOUT_SECONDS,
            max_output=MAX_OUTPUT,
        )
    except Exception as exc:  # noqa: BLE001
        return f"错误：{exc}"
