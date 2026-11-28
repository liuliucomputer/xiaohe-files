"""agent/tools/read_file.py：读文件工具。"""
from __future__ import annotations

from pathlib import Path

from agent.tools.path_safety import resolve_allowed_path

NAME = "read_file"
DESCRIPTION = "读取指定文本文件的内容。"
PARAMETERS = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "要读取的文件路径"},
    },
    "required": ["path"],
}

MAX_BYTES = 2000


def run(path: str, allowed_roots=None, **_kwargs) -> str:
    """读取文本文件，返回内容；超长截断，出错返回错误信息。"""
    try:
        raw_path = Path(path).expanduser()
        if not raw_path.is_file():
            return f"错误：文件不存在 {path}"
        target = resolve_allowed_path(
            raw_path,
            allowed_roots,
            must_exist=True,
        )
        original_size = target.stat().st_size
        with target.open("rb") as f:
            raw_content = f.read(MAX_BYTES + 4)
        content = raw_content.decode("utf-8", errors="replace")
        truncated = original_size > len(raw_content) or len(content) > MAX_BYTES
        if len(content) > MAX_BYTES:
            content = content[:MAX_BYTES]
        if truncated:
            content += f"\n...(已截断，原 {original_size} 字节)"
        return content
    except PermissionError as exc:
        return f"错误：{exc}"
    except Exception as exc:  # noqa: BLE001 —— 工具需把错误作为文本返回给 LLM
        return f"错误：读取失败 {exc}"
