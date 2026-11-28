"""工具执行期间共享的取消检查。"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Iterator, Optional


_cancel_checker: ContextVar[Optional[Callable[[], bool]]] = ContextVar(
    "xiaohe_cancel_checker",
    default=None,
)


@contextmanager
def use_cancel_checker(
    checker: Optional[Callable[[], bool]],
) -> Iterator[None]:
    """在当前执行上下文中安装取消检查函数。"""
    token = _cancel_checker.set(checker)
    try:
        yield
    finally:
        _cancel_checker.reset(token)


def is_cancelled() -> bool:
    """返回当前工具调用是否已收到取消请求。"""
    checker = _cancel_checker.get()
    return bool(checker and checker())
