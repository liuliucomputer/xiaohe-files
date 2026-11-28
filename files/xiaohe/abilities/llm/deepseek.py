"""abilities/llm/deepseek.py：DeepSeek LLM 实现（OpenAI 兼容）。

基于 openai SDK，通过 DeepSeek 的 OpenAI 兼容接口调用。
base / model / api_key 均从 core.config 读取（其值来自环境变量），
本模块不硬编码任何真实密钥或接口。
"""
from __future__ import annotations

import json
from typing import Iterator, List

from core import config
from abilities.llm.base import LLMProvider


class DeepSeekProvider(LLMProvider):
    """DeepSeek 大模型提供者，通过 OpenAI 兼容协议。

    参数：
        client: openai.OpenAI 客户端实例（便于测试时注入 fake）。
               缺省时按接口地址 + key 创建真实客户端。
    """

    def __init__(self, client=None, api_key=None, base_url=None, model=None):
        if client is None:
            import openai

            client = openai.OpenAI(
                api_key=api_key if api_key is not None else config.deepseek_api_key(),
                base_url=base_url if base_url is not None else config.deepseek_base(),
            )
        self._client = client
        self._model = model if model is not None else config.deepseek_model()

    def chat(self, messages: List[dict]) -> str:
        """非流式对话，返回完整回复文本。"""
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            stream=False,
        )
        return response.choices[0].message.content

    def generate(self, messages: List[dict], tools=None) -> dict:
        """非流式生成，支持 function calling。

        返回 {"content": ..., "tool_calls": [...]}。
        """
        kwargs = {"model": self._model, "messages": messages, "stream": False}
        if tools:
            kwargs["tools"] = tools
        response = self._client.chat.completions.create(**kwargs)
        message = response.choices[0].message

        content = getattr(message, "content", None)
        tool_calls = []
        raw_calls = getattr(message, "tool_calls", None) or []
        for tc in raw_calls:
            fn = getattr(tc, "function", None)
            if fn is None:
                continue
            name = getattr(fn, "name", "")
            args_str = getattr(fn, "arguments", "{}") or "{}"
            arguments = _parse_arguments(args_str)
            tool_calls.append({"name": name, "arguments": arguments})

        return {"content": content, "tool_calls": tool_calls}

    def stream(self, messages: List[dict]) -> Iterator[str]:
        """流式对话，逐段产出回复内容增量。"""
        response = self._client.chat.completions.create(
            model=self._model,
            messages=messages,
            stream=True,
        )
        for chunk in response:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
            if content:
                yield content

    def stream_with_tools(
        self,
        messages: List[dict],
        tools=None,
    ) -> Iterator[dict]:
        """单次流式请求，并在结束时产出完整工具调用。"""
        kwargs = {"model": self._model, "messages": messages, "stream": True}
        if tools:
            kwargs["tools"] = tools
        response = self._client.chat.completions.create(**kwargs)
        buffers = {}

        for chunk in response:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            content = getattr(delta, "content", None)
            if content:
                yield {"type": "content", "content": content}
            for tool_call in getattr(delta, "tool_calls", None) or []:
                index = getattr(tool_call, "index", 0) or 0
                buffer = buffers.setdefault(
                    index,
                    {"name": "", "arguments": ""},
                )
                function = getattr(tool_call, "function", None)
                if function is None:
                    continue
                name = getattr(function, "name", None)
                arguments = getattr(function, "arguments", None)
                if name:
                    buffer["name"] += name
                if arguments:
                    buffer["arguments"] += arguments

        if buffers:
            tool_calls = []
            for index in sorted(buffers):
                buffer = buffers[index]
                tool_calls.append({
                    "name": buffer["name"],
                    "arguments": _parse_arguments(buffer["arguments"]),
                })
            yield {"type": "tool_calls", "tool_calls": tool_calls}


def _parse_arguments(raw: str) -> dict:
    """解析工具参数，非对象 JSON 按空参数处理。"""
    try:
        value = json.loads(raw)
    except (ValueError, TypeError):
        return {}
    return value if isinstance(value, dict) else {}
