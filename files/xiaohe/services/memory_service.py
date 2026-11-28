"""services/memory_service.py：长期记忆 + 短期记忆。

ShortTermMemory：会话消息列表（多轮连续对话）。
LongTermMemory：SQLite 持久化的用户个人信息/习惯。
"""
from __future__ import annotations

import copy
import json
from typing import List, Optional

from storage.sqlite import SQLiteStore


class ShortTermMemory:
    """短期记忆：维护 OpenAI 格式的会话消息列表。

    规则（架构文档 6.3 节）：
        - 初始为 [{"role": "system", "content": system_prompt}]。
        - 固定保留 system 消息与第一条用户消息（原始需求锚点）。
        - max_messages / max_chars 双预算裁剪，从最新往回保留。
    """

    def __init__(
        self,
        system_prompt: str,
        max_messages: int = 60,
        max_chars: int = 60000,
    ) -> None:
        self._system_prompt = system_prompt
        self._max_messages = max_messages
        self._max_chars = max_chars
        self._messages: List[dict] = [{"role": "system", "content": system_prompt}]

    def add_user(self, content: str) -> None:
        self._messages.append({"role": "user", "content": content})
        self._trim()

    def add_assistant(self, content: str) -> None:
        self._messages.append({"role": "assistant", "content": content})
        self._trim()

    def append(self, message: dict) -> None:
        """直接追加一条任意角色消息（如 tool_calls / tool 结果）。"""
        self._messages.append(message)
        self._trim()

    def messages(self) -> List[dict]:
        """返回当前消息列表（不含内部裁剪副作用）。"""
        return list(self._messages)

    def snapshot(self) -> List[dict]:
        """返回可安全恢复的深拷贝快照。"""
        return copy.deepcopy(self._messages)

    def restore(self, messages: List[dict]) -> None:
        """恢复到此前保存的快照，用于取消未完成的一轮对话。"""
        self._messages = copy.deepcopy(messages)

    def clear(self) -> None:
        """清空会话，恢复到仅含 system 消息的初始态。"""
        self._messages = [{"role": "system", "content": self._system_prompt}]

    def _trim(self) -> None:
        """按双预算保留最近完整消息组，且不拆散锚点。"""
        # 下标 0 为 system，下标 1 为锚点（若存在）
        head = self._messages[:2]  # [system, 首条 user]
        tail = self._messages[2:]
        groups = self._group_messages(tail)

        kept_groups = []
        kept_count = len(head)
        chars = 0
        for group in reversed(groups):
            group_chars = sum(_message_size(msg) for msg in group)
            exceeds_count = kept_count + len(group) > self._max_messages
            exceeds_chars = chars + group_chars > self._max_chars
            if kept_groups and (exceeds_count or exceeds_chars):
                break
            # 至少保留最新消息组；完整 tool 组优先于条数上限。
            kept_groups.append(group)
            kept_count += len(group)
            chars += group_chars

        kept = [
            msg
            for group in reversed(kept_groups)
            for msg in group
        ]

        self._messages = head + kept

    @staticmethod
    def _group_messages(messages: List[dict]) -> List[List[dict]]:
        """把 assistant(tool_calls) 与紧随其后的 tool 结果合成原子组。"""
        groups: List[List[dict]] = []
        i = 0
        while i < len(messages):
            message = messages[i]
            is_tool_owner = (
                message.get("role") == "assistant"
                and bool(message.get("tool_calls"))
            )
            if is_tool_owner or message.get("role") == "tool":
                j = i + 1
                while j < len(messages) and messages[j].get("role") == "tool":
                    j += 1
                groups.append(messages[i:j])
                i = j
                continue
            groups.append([message])
            i += 1
        return groups


def _message_size(message: dict) -> int:
    """估算一条消息占用的上下文字符数，包含工具参数。"""
    size = len(str(message.get("content", "")))
    tool_calls = message.get("tool_calls")
    if tool_calls:
        size += len(json.dumps(tool_calls, ensure_ascii=False))
    return size


class LongTermMemory:
    """长期记忆：SQLite 持久化用户个人信息与习惯。

    通过 SQLiteStore 的 KV 表 user_facts 存储，
    由 save_user_info / get_user_info 工具读写。
    """

    def __init__(self, db_path: str) -> None:
        self._store = SQLiteStore(db_path)

    def save(self, key: str, value: str) -> None:
        self._store.set(key, value)

    def get(self, key: str) -> Optional[str]:
        return self._store.get(key)

    def get_context(self) -> str:
        """生成「你已知关于用户的信息」列表，供拼进系统提示词。

        无长期记忆时返回空字符串。
        """
        facts = self._store.all()
        if not facts:
            return ""
        lines = [f"- {k}: {v}" for k, v in sorted(facts.items())]
        return "你已知关于用户的以下信息：\n" + "\n".join(lines)

    def clear(self) -> None:
        for key in list(self._store.all().keys()):
            self._store.delete(key)

    def close(self) -> None:
        self._store.close()

