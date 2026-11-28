"""agent/tools/get_user_info.py：读取用户信息工具（长期记忆）。"""
from __future__ import annotations

NAME = "get_user_info"
DESCRIPTION = "从长期记忆中读取某条用户个人信息或习惯。"
PARAMETERS = {
    "type": "object",
    "properties": {
        "key": {"type": "string", "description": "要查询的信息键名，如「姓名」「职业」「喜欢的颜色」"},
    },
    "required": ["key"],
}


def run(key: str, memory=None, **_kwargs) -> str:
    """从长期记忆读取指定 key，未找到时返回提示。"""
    value = memory.get(key) if memory else None
    if value is None:
        return f"未找到关于「{key}」的记录。"
    return f"{key}：{value}"
