"""agent/tools/code_safety.py：Python 代码安全校验。

检测高危模式，用于危险操作确认（非沙箱——注释明确说明）。
"""
from __future__ import annotations

import ast


_SAFE_IMPORTS = {
    "collections",
    "datetime",
    "decimal",
    "fractions",
    "functools",
    "itertools",
    "json",
    "math",
    "random",
    "re",
    "statistics",
    "string",
    "textwrap",
}
_DANGEROUS_CALLS = {
    "__import__",
    "breakpoint",
    "compile",
    "delattr",
    "eval",
    "exec",
    "getattr",
    "globals",
    "locals",
    "open",
    "setattr",
    "vars",
}
_DANGEROUS_ATTRIBUTES = {
    "chmod",
    "chown",
    "mkdir",
    "open",
    "popen",
    "remove",
    "rename",
    "replace",
    "rmdir",
    "system",
    "touch",
    "unlink",
    "write",
    "write_bytes",
    "write_text",
}


def check_code_safety(code: str) -> str:
    """检测代码是否含高危模式。

    返回：
        "safe"       —— 正常，可直接执行。
        "dangerous"  —— 含高危模式，需用户确认。
    注意：这是 AST 静态分级，不是沙箱，仍不能隔离任意 Python 代码。
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return "dangerous"

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".", 1)[0] not in _SAFE_IMPORTS:
                    return "dangerous"
        elif isinstance(node, ast.ImportFrom):
            if node.level or (
                (node.module or "").split(".", 1)[0] not in _SAFE_IMPORTS
            ):
                return "dangerous"
        elif isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name in _DANGEROUS_CALLS:
                return "dangerous"
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in _DANGEROUS_ATTRIBUTES
            ):
                return "dangerous"
        elif isinstance(node, ast.Delete):
            return "dangerous"
        elif isinstance(node, ast.Name) and node.id.startswith("__"):
            return "dangerous"
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                return "dangerous"
            if node.attr in _DANGEROUS_ATTRIBUTES:
                return "dangerous"
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if "\x00" in node.value:
                return "dangerous"
    return "safe"


def _call_name(node: ast.expr) -> str:
    """返回简单调用的名称，用于识别危险内置函数。"""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""
