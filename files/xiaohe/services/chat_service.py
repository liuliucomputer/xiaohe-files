"""services/chat_service.py：一轮文字对话编排。

编排 AgentRuntime（ReAct 循环 + 工具调用 + 权限模式）实现流式连续对话。
ChatService 持有 AgentRuntime 与短期记忆，只做高层编排。
"""
from __future__ import annotations

from typing import Callable, Iterator, Optional

from abilities.llm.base import LLMProvider
from agent.runtime import (
    PERMISSION_ASK,
    PERMISSION_FULL,
    AgentRuntime,
)
from agent.tools.registry import ToolRegistry
from services.memory_service import ShortTermMemory

# 确认/取消的判定词
_CONFIRM_WORDS = ("确认", "确定", "同意", "继续", "yes", "ok", "confirm")
_CANCEL_WORDS = ("取消", "放弃", "停止", "no", "cancel")


def confirmation_decision(user_text: str) -> Optional[bool]:
    """把用户回复映射为确认(True)/取消(False)/None（非确认请求）。"""
    text = user_text.strip().lower().rstrip("。.!！?？")
    if text in _CANCEL_WORDS:
        return False
    if text in _CONFIRM_WORDS:
        return True
    return None


class ChatService:
    """文字聊天编排：一次处理一轮用户输入，流式产出助手回复。"""

    def __init__(
        self,
        llm: LLMProvider,
        memory: Optional[ShortTermMemory] = None,
        registry: Optional[ToolRegistry] = None,
        system_prompt: str = "",
    ) -> None:
        self._memory = memory or ShortTermMemory(system_prompt=system_prompt)
        self._registry = registry or ToolRegistry()
        self._runtime = AgentRuntime(
            llm=llm, registry=self._registry, memory=self._memory
        )

    @property
    def memory(self) -> ShortTermMemory:
        return self._memory

    @property
    def runtime(self) -> AgentRuntime:
        return self._runtime

    def has_pending(self) -> bool:
        return self._runtime.has_pending()

    def set_permission_mode(self, full_access: bool) -> None:
        """切换权限：full_access=True -> 完全访问，否则请求批准。"""
        mode = PERMISSION_FULL if full_access else PERMISSION_ASK
        self._runtime.set_permission_mode(mode)

    def stream(
        self,
        user_text: str,
        is_cancelled: Optional[Callable[[], bool]] = None,
        on_activity: Optional[Callable[[str], None]] = None,
    ) -> Iterator[str]:
        """处理一轮用户输入，流式产出助手回复。

        若有待确认操作，把用户回复映射为确认/取消。
        """
        if self.has_pending():
            decision = confirmation_decision(user_text)
            if decision is None:
                yield "请回复「确认」或「取消」。"
                return
            yield self._runtime.resolve_pending(
                decision,
                is_cancelled=is_cancelled,
                on_activity=on_activity,
            )
            return
        yield from self._runtime.run_stream(
            user_text,
            is_cancelled=is_cancelled,
            on_activity=on_activity,
        )

    def chat(self, user_text: str) -> str:
        """非流式：返回完整回复。"""
        if self.has_pending():
            decision = confirmation_decision(user_text)
            if decision is None:
                return "请回复「确认」或「取消」。"
            return self._runtime.resolve_pending(decision)
        return self._runtime.run(user_text)

    def clear(self) -> None:
        self._memory.clear()
