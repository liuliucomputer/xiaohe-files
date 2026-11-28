"""abilities/llm/base.py：LLM 抽象接口。

定义 LLMProvider 抽象基类，上层只依赖此抽象，不感知具体厂商。
具体实现（如 DeepSeekProvider）必须实现 chat() 与 stream() 两个方法，
并可选覆盖 generate() / stream_with_tools() 以支持 function calling。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator, List, Optional


class LLMProvider(ABC):
    """大模型提供者的抽象接口（OpenAI 兼容）。

    消息格式为 OpenAI 风格：List[{"role": str, "content": str}, ...]。
    """

    @abstractmethod
    def chat(self, messages: List[dict]) -> str:
        """非流式对话：传入消息列表，返回完整回复文本。"""
        raise NotImplementedError

    @abstractmethod
    def stream(self, messages: List[dict]) -> Iterator[str]:
        """流式对话：传入消息列表，逐段产出回复文本增量。"""
        raise NotImplementedError

    def generate(
        self,
        messages: List[dict],
        tools: Optional[List[dict]] = None,
    ) -> dict:
        """非流式生成，支持 function calling。

        返回 dict：
            content: str | None      —— 文本回复（仅在纯文本轮非空）
            tool_calls: list[dict]   —— 工具调用列表，每项含 name/arguments

        默认实现：不传 tools 时退化为 chat()；传 tools 时子类应覆盖实现。
        """
        if tools:
            raise NotImplementedError("该 LLMProvider 未实现 function calling")
        return {"content": self.chat(messages), "tool_calls": []}

    def stream_with_tools(
        self,
        messages: List[dict],
        tools: Optional[List[dict]] = None,
    ) -> Iterator[dict]:
        """单次流式生成，同时支持文本和 function calling。

        事件格式：
            {"type": "content", "content": str}
            {"type": "tool_calls", "tool_calls": list[dict]}

        默认实现不支持原生流式工具调用：有工具时退化为一次
        generate()，无工具时直接使用 stream()。
        """
        if not tools:
            for chunk in self.stream(messages):
                yield {"type": "content", "content": chunk}
            return

        result = self.generate(messages, tools=tools)
        tool_calls = result.get("tool_calls") or []
        if tool_calls:
            yield {"type": "tool_calls", "tool_calls": tool_calls}
            return
        content = result.get("content") or ""
        if content:
            yield {"type": "content", "content": content}

