"""agent/tools/execute_powershell.py：Shell（PowerShell）执行工具。"""
from __future__ import annotations

from agent.tools.powershell_safety import classify_powershell_risk
from agent.tools.subprocess_safety import run_captured

NAME = "execute_powershell"
DESCRIPTION = "执行一条 PowerShell/Shell 命令，返回输出。执行前建议先调用 system_info 了解环境。"
PARAMETERS = {
    "type": "object",
    "properties": {
        "command": {"type": "string", "description": "要执行的 PowerShell 命令"},
    },
    "required": ["command"],
}

TIMEOUT_SECONDS = 15
MAX_OUTPUT = 2000


def classify(arguments: dict) -> str:
    """返回命令风险档位 safe/dangerous/forbidden。"""
    return classify_powershell_risk(arguments.get("command", ""))


def needs_confirmation(arguments: dict) -> bool:
    """危险操作（dangerous）需确认；forbidden 单独处理（直接拒绝）。"""
    return classify(arguments) == "dangerous"


def is_forbidden(arguments: dict) -> bool:
    return classify(arguments) == "forbidden"


def run(command: str, **_kwargs) -> str:
    """执行 PowerShell 命令并返回输出（超时截断）。"""
    try:
        return run_captured(
            ["powershell", "-NoProfile", "-Command", command],
            timeout_seconds=TIMEOUT_SECONDS,
            max_output=MAX_OUTPUT,
        )
    except Exception as exc:  # noqa: BLE001
        return f"错误：{exc}"
