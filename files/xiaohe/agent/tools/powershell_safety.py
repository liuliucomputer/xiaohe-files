"""agent/tools/powershell_safety.py：PowerShell 命令风险分级。

三档：safe（直接执行）/ dangerous（需确认）/ forbidden（直接拒绝）。
注意：这是字符串匹配分级，不是沙箱，别名/混淆可绕过。
"""
from __future__ import annotations

# 直接拒绝：任何权限模式都不执行
FORBIDDEN_PATTERNS = [
    "format ",
    "format-",
    "diskpart",
    "remove-partition",
    "clear-disk",
    "set-executionpolicy",
    "disable-firewall",
    "set-firewall",
    "rm -rf",
    "del /s",
    "del /f /s",
    "remove-item -recurse",
    "ri -recurse",
    "erase ",
    "rd /",
    "rmdir ",
    "stop-computer",
    "restart-computer",
    "shutdown",
]

# 危险：请求批准模式下需确认
DANGEROUS_PATTERNS = [
    "remove-item",
    "del ",
    "del /",
    "rm ",
    "move-item",
    "rename-item",
    "set-content",
    "add-content",
    "out-file",
    "new-item",
    "copy-item",
    "start-process",
    "stop-process",
    "taskkill",
    "invoke-webrequest",
    "invoke-restmethod",
    "new-service",
    "remove-service",
    "reg ",
    "regedit",
    "set-itemproperty",
    "remove-itemproperty",
    "whoami",
    "get-credential",
    "net user",
    "net localgroup",
]

SAFE_SIMPLE_COMMANDS = {"get-date", "get-process"}
_UNSAFE_SYNTAX = set(";|&><`$()[]{}\r\n")


def classify_powershell_risk(command: str) -> str:
    """对命令分级，返回 safe / dangerous / forbidden。"""
    lower = command.strip().lower()
    for p in FORBIDDEN_PATTERNS:
        if p in lower:
            return "forbidden"
    for p in DANGEROUS_PATTERNS:
        if p in lower:
            return "dangerous"
    if not lower or any(char in _UNSAFE_SYNTAX for char in lower):
        return "dangerous"
    command_name = lower.split(maxsplit=1)[0]
    if command_name in SAFE_SIMPLE_COMMANDS:
        return "safe"
    return "dangerous"
