"""agent/tools/save_user_info.py：保存用户信息工具（长期记忆）。"""
from __future__ import annotations

NAME = "save_user_info"
DESCRIPTION = "把用户的个人信息或习惯写入长期记忆（持久化）。"
PARAMETERS = {
    "type": "object",
    "properties": {
        "key": {"type": "string", "description": "信息的键名，如「姓名」「职业」「喜欢的颜色」"},
        "value": {"type": "string", "description": "信息的具体内容"},
    },
    "required": ["key", "value"],
}


def run(key: str, value: str, memory=None, **_kwargs) -> str:
    """写入长期记忆，返回确认。"""
    if memory:
        memory.save(key, value)
    return f"已记住：{key} = {value}"
