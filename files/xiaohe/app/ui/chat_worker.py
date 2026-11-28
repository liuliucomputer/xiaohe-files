"""app/ui/chat_worker.py：聊天后台 QThread Worker。

在后台线程跑 ChatService.stream，逐 chunk 发信号给主线程，支持中断。
"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from services.chat_service import ChatService


class ChatWorker(QThread):
    """在后台线程执行流式聊天。

    信号：
        chunk(str):    一个流式增量。
        finished_ok(): 正常完成（完整回复已写回记忆）。
        cancelled():   已完成取消并回滚未提交的回合。
        failed(str):   出错（携带错误信息）。
    """

    chunk = Signal(str)
    activity = Signal(str)
    finished_ok = Signal()
    cancelled = Signal()
    failed = Signal(str)

    def __init__(self, service: ChatService, user_text: str, parent=None):
        super().__init__(parent)
        self._service = service
        self._user_text = user_text

    def run(self) -> None:
        stream = None
        try:
            stream = self._service.stream(
                self._user_text,
                is_cancelled=self.isInterruptionRequested,
                on_activity=self.activity.emit,
            )
            for chunk in stream:
                if self.isInterruptionRequested():
                    break
                self.chunk.emit(chunk)
            if self.isInterruptionRequested():
                self.cancelled.emit()
            else:
                self.finished_ok.emit()
        except Exception as exc:  # noqa: BLE001 —— 后台线程需兜底上报错误
            if self.isInterruptionRequested():
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))
        finally:
            close = getattr(stream, "close", None)
            if callable(close):
                close()
