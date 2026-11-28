"""agent/tools/registry.py：ToolRegistry 工具注册表。

维护映射：schema（OpenAI function 格式）、callable、confirmer（是否需确认）、
forbidden checker（任何权限模式都拒绝）。
confirmer 支持布尔或可调用（接收 arguments 判断是否危险）。
"""
from __future__ import annotations

from typing import Callable, Dict, List, Optional, Union


class ToolRegistry:
    """工具注册表：注册工具并提供 OpenAI function schema。"""

    def __init__(self) -> None:
        self._schemas: Dict[str, dict] = {}
        self._callables: Dict[str, Callable] = {}
        self._confirmers: Dict[str, Union[bool, Callable]] = {}
        self._forbidden: Dict[str, Callable] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: dict,
        fn: Callable[..., str],
        needs_confirmation: Union[bool, Callable] = False,
        forbidden_checker: Optional[Callable] = None,
    ) -> None:
        self._schemas[name] = {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": parameters,
            },
        }
        self._callables[name] = fn
        self._confirmers[name] = needs_confirmation
        if forbidden_checker is not None:
            self._forbidden[name] = forbidden_checker

    def openai_schemas(self) -> List[dict]:
        return list(self._schemas.values())

    def has(self, name: str) -> bool:
        return name in self._callables

    def needs_confirmation(self, name: str, arguments: dict) -> bool:
        """判断某工具的某次调用是否属危险操作、需确认。"""
        confirmer = self._confirmers.get(name, False)
        if callable(confirmer):
            return confirmer(arguments)
        return bool(confirmer)

    def is_forbidden(self, name: str, arguments: dict) -> bool:
        checker = self._forbidden.get(name)
        if checker is None:
            return False
        return checker(arguments)

    def call(self, name: str, arguments: dict) -> str:
        if name not in self._callables:
            raise KeyError(f"未注册的工具：{name}")
        return self._callables[name](**arguments)

    def names(self) -> List[str]:
        return list(self._callables.keys())
