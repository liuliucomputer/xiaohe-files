"""agent/tools/write_file.py：写文件工具。"""
from __future__ import annotations

from agent.tools.path_safety import resolve_allowed_path

NAME = "write_file"
DESCRIPTION = "把文本内容写入指定文件（覆盖写入）。"
PARAMETERS = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "要写入的文件路径"},
        "content": {"type": "string", "description": "要写入的文本内容"},
    },
    "required": ["path", "content"],
}


def run(path: str, content: str, allowed_roots=None, **_kwargs) -> str:
    """写入文本文件（覆盖），成功后返回简短确认。"""
    try:
        target = resolve_allowed_path(
            path,
            allowed_roots,
            must_exist=False,
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8") as f:
            f.write(content)
        return f"成功：已写入 {target}"
    except PermissionError as exc:
        return f"错误：{exc}"
    except Exception as exc:  # noqa: BLE001
        return f"错误：写入失败 {exc}"
