"""app/ui/chat_window.py：文字聊天窗。

组件树（严格对齐界面规格第三节）：
    ChatWindow(QWidget, objectName="chatWindow")
    ├─ history(QListWidget, objectName="history")
    │    └─ QListWidgetItem + setItemWidget
    │         └─ _BubbleWidget(QWidget)
    │              └─ label(QLabel, objectName=userBubble/assistantBubble/toolStatus)
    ├─ statusLabel(QLabel, objectName="statusLabel")
    └─ inputArea(ChatInputArea, objectName="chatInputArea")
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui import markdown, theme
from app.ui.chat_input import ChatInputArea
from app.ui.chat_worker import ChatWorker
from services.chat_service import ChatService

# 尺寸常量（规格第一节/第三节）
WINDOW_WIDTH = 1120
WINDOW_HEIGHT = 640
WINDOW_MIN_WIDTH = 720
WINDOW_MIN_HEIGHT = 480
USER_BUBBLE_MIN_WIDTH = 80             # 用户气泡最小宽
USER_BUBBLE_MIN_HEIGHT = 32            # 用户单行文字视觉居中高度
USER_TEXT_LINE_HEIGHT = 100            # 用户输入使用紧凑行高
HISTORY_VIEWPORT_RIGHT_MARGIN = 4      # 气泡宽 = 视口宽 - 4px
STATUS_MIN_HEIGHT = 16                 # 状态小字最小高
BUBBLE_MIN_HEIGHT = 24                 # 普通气泡最小高
BUBBLE_MARGIN_NORMAL = 6               # 上下 margin 普通 6px / 状态 2px
BUBBLE_MARGIN_STATUS = 2
BUBBLE_SIDE_MARGIN = 2                 # 左右 margin 2px
USER_BUBBLE_MARGIN_TOP = 9
USER_BUBBLE_MARGIN_BOTTOM = 3


class _BubbleWidget(QWidget):
    """单条消息的气泡容器。”

    kind: 'user' | 'assistant' | 'tool'
    """

    def __init__(self, text: str, kind: str = "user", dark: bool = False,
                 parent=None):
        super().__init__(parent)
        self.kind = kind
        self._dark = dark
        self._text = text
        self._build()

    def _build(self) -> None:
        layout = QHBoxLayout(self)
        if self.kind == "tool":
            layout.setContentsMargins(BUBBLE_SIDE_MARGIN, BUBBLE_MARGIN_STATUS,
                                      BUBBLE_SIDE_MARGIN, BUBBLE_MARGIN_STATUS)
        elif self.kind == "user":
            layout.setContentsMargins(
                BUBBLE_SIDE_MARGIN,
                USER_BUBBLE_MARGIN_TOP,
                BUBBLE_SIDE_MARGIN,
                USER_BUBBLE_MARGIN_BOTTOM,
            )
        else:
            layout.setContentsMargins(BUBBLE_SIDE_MARGIN, BUBBLE_MARGIN_NORMAL,
                                      BUBBLE_SIDE_MARGIN, BUBBLE_MARGIN_NORMAL)
        layout.setSpacing(0)

        self.label = QLabel(self)
        if self.kind == "user":
            self.label.setObjectName("userBubble")
        elif self.kind == "assistant":
            self.label.setObjectName("assistantBubble")
        else:
            self.label.setObjectName("toolStatus")

        self.label.setWordWrap(True)
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        if self.kind == "tool":
            self.label.setMinimumHeight(STATUS_MIN_HEIGHT)
            self.label.setTextFormat(Qt.PlainText)
            self.label.setText(self._text)
        elif self.kind == "assistant":
            self.label.setMinimumHeight(BUBBLE_MIN_HEIGHT)
            self.label.setTextFormat(Qt.RichText)
            self.label.setText(markdown.to_html(self._text))
        else:  # user
            self.label.setMinimumHeight(USER_BUBBLE_MIN_HEIGHT)
            self.label.setTextFormat(Qt.RichText)
            self.label.setText(
                markdown.to_html(
                    self._text,
                    line_height=USER_TEXT_LINE_HEIGHT,
                )
            )
            self.label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        if self.kind == "user":
            layout.addWidget(self.label)  # 占满
        elif self.kind == "assistant":
            # 助手气泡：文字靠左，但 label 需填满气泡宽度，
            # 使长文本跟随当前视口宽度换行。
            self.label.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                self.label.sizePolicy().verticalPolicy(),
            )
            layout.addWidget(self.label, 1)
        else:
            layout.addWidget(self.label)
            layout.addStretch(1)

        self._apply_style()

    def _apply_style(self) -> None:
        t = theme.get_theme(self._dark)
        if self.kind == "user":
            self.label.setStyleSheet(
                f"""
                QLabel#userBubble {{
                    background: {t['user_bg']};
                    color: {t['user_fg']};
                    border-radius: {t['user_radius']};
                    padding: {t['user_padding']};
                    font-family: {theme.FONT_FAMILY};
                    font-size: {theme.BODY_FONT_PX}px;
                }}
                """
            )
        elif self.kind == "assistant":
            self.label.setStyleSheet(
                f"""
                QLabel#assistantBubble {{
                    background: transparent;
                    color: {t['assistant_fg']};
                    padding: {t['assistant_padding']};
                    font-family: {theme.FONT_FAMILY};
                    font-size: {theme.BODY_FONT_PX}px;
                }}
                """
            )
        else:  # tool status
            self.label.setStyleSheet(
                f"""
                QLabel#toolStatus {{
                    background: transparent;
                    color: {t['status_small_fg']};
                    font-family: {theme.FONT_FAMILY};
                    font-size: {theme.STATUS_FONT_PX}px;
                }}
                """
            )

    def set_text(self, text: str) -> None:
        """更新气泡文本（流式增量更新用）。"""
        self._text = text
        if self.kind == "tool":
            self.label.setText(text)
        elif self.kind == "user":
            self.label.setText(
                markdown.to_html(
                    text,
                    line_height=USER_TEXT_LINE_HEIGHT,
                )
            )
        else:
            self.label.setText(markdown.to_html(text))

    def content_width(self) -> int:
        """返回文字排版宽度（用于计算高度）。"""
        label = self.label
        return label.sizeHint().width()

    def compute_height(self, width: int) -> int:
        """按宽度计算气泡高度 = label.heightForWidth + 上下 margin×2。"""
        label = self.label
        if self.kind == "tool":
            margin_v = BUBBLE_MARGIN_STATUS * 2
        elif self.kind == "user":
            margin_v = USER_BUBBLE_MARGIN_TOP + USER_BUBBLE_MARGIN_BOTTOM
        else:
            margin_v = BUBBLE_MARGIN_NORMAL * 2
        text_h = label.heightForWidth(width)
        return text_h + margin_v


class ChatWindow(QWidget):
    """聊天窗口主容器（初始 1120×640，可调整尺寸）。"""

    def __init__(self, service: ChatService = None, dark: bool = False,
                 parent=None):
        super().__init__(parent)
        self.setObjectName("chatWindow")
        self.setWindowTitle("好课优选-小何")
        self._dark = dark
        self._busy = False
        self._service = service
        self._worker = None
        self._activity_item = None
        self._close_when_worker_stopped = False
        self._layout_timer = QTimer(self)
        self._layout_timer.setSingleShot(True)
        self._layout_timer.timeout.connect(self._relayout_history)
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.timeout.connect(self._scroll_to_bottom)
        self._titlebar_timer = QTimer(self)
        self._titlebar_timer.setSingleShot(True)
        self._titlebar_timer.timeout.connect(self._apply_titlebar_theme)
        self._build_ui()
        self._apply_window_style()

    def _build_ui(self) -> None:
        self.setMinimumSize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.resize(WINDOW_WIDTH, WINDOW_HEIGHT)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 消息历史
        self.history = QListWidget(self)
        self.history.setObjectName("history")
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.history.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.history.setSpacing(0)
        self.history.viewport().installEventFilter(self)

        # 状态标签
        self.statusLabel = QLabel(self)
        self.statusLabel.setObjectName("statusLabel")
        self.statusLabel.setTextFormat(Qt.PlainText)

        # 输入区
        self.inputArea = ChatInputArea(self, dark=self._dark)

        layout.addWidget(self.history, 1)  # 拉伸
        layout.addWidget(self.statusLabel)
        layout.addWidget(self.inputArea)

        # 信号
        self.inputArea.submitted.connect(self._on_submit)
        self.inputArea.interrupted.connect(self._on_interrupt)
        self.inputArea.permission_changed.connect(self._on_permission_changed)

        self._apply_status_style()

    def _apply_window_style(self) -> None:
        t = theme.get_theme(self._dark)
        self.setStyleSheet(
            f"""
            QWidget#chatWindow {{
                background: {t['window_bg']};
                font-family: {theme.FONT_FAMILY};
                font-size: {theme.BODY_FONT_PX}px;
            }}
            QListWidget#history {{
                background: {t['history_bg']};
                border: none;
            }}
            """
        )

    def _apply_status_style(self) -> None:
        t = theme.get_theme(self._dark)
        self.statusLabel.setStyleSheet(
            f"""
            QLabel#statusLabel {{
                color: {t['status_label_fg']};
                font-family: {theme.FONT_FAMILY};
                font-size: {theme.STATUS_LABEL_PX}px;
                padding: 2px 4px;
            }}
            """
        )

    # ---- 气泡追加 ----
    def _add_bubble(self, text: str, kind: str) -> QListWidgetItem:
        widget = _BubbleWidget(text, kind=kind, dark=self._dark)
        item = QListWidgetItem(self.history)
        # 计算宽度与高度
        width = self._bubble_width()
        height = widget.compute_height(width)
        widget.setFixedWidth(width)
        item.setSizeHint(QSize(width, height))
        self.history.setItemWidget(item, widget)
        item.setData(Qt.UserRole, {"kind": kind, "widget": widget})
        self.history.scrollToBottom()
        return item

    def _on_permission_changed(self, full_access: bool) -> None:
        """权限下拉切换：联动 ChatService 的权限模式。"""
        if self._service is not None:
            self._service.set_permission_mode(full_access)

    def _on_submit(self, text: str) -> None:
        """发送流程（严格顺序）：清空→加用户气泡→加空助手气泡→真实流式。"""
        if self._service is None:
            self._append_tool_status("错误：未装配 ChatService")
            return

        self.inputArea.clear_input()
        self._add_bubble(text, kind="user")
        self._assistant_item = self._add_bubble("", kind="assistant")

        # 进入忙碌态
        self._set_busy(True)

        # 当前执行步骤
        self._activity_item = self._append_tool_status("正在准备处理任务。")

        # 后台线程执行真实流式
        self._stream_accum = ""
        self._worker = ChatWorker(self._service, text, parent=self)
        self._worker.chunk.connect(self._on_chunk)
        self._worker.activity.connect(self._on_activity)
        self._worker.finished_ok.connect(self._on_finished)
        self._worker.cancelled.connect(self._on_cancelled)
        self._worker.failed.connect(self._on_failed)
        worker = self._worker
        worker.finished.connect(
            lambda: self._on_worker_finished(worker)
        )
        self._worker.start()

    def _on_chunk(self, chunk: str) -> None:
        """增量更新最后一条助手气泡。"""
        self._stream_accum += chunk
        widget = self._assistant_item.data(Qt.UserRole)["widget"]
        widget.set_text(self._stream_accum)
        width = self._bubble_width()
        height = widget.compute_height(width)
        widget.setFixedWidth(width)
        self._assistant_item.setSizeHint(QSize(width, height))
        self.history.scrollToBottom()

    def _on_activity(self, text: str) -> None:
        """更新当前正在执行的实际步骤。"""
        if not text or self._activity_item is None:
            return
        data = self._activity_item.data(Qt.UserRole)
        if not data:
            return
        widget = data["widget"]
        if widget.label.text() == text:
            return
        widget.set_text(text)
        width = self._bubble_width()
        height = widget.compute_height(width)
        widget.setFixedWidth(width)
        self._activity_item.setSizeHint(QSize(width, height))
        self.history.scrollToBottom()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._apply_titlebar_theme()
        self._titlebar_timer.start(0)

    def _apply_titlebar_theme(self) -> None:
        theme.apply_native_titlebar(self, self._dark)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._layout_timer.start(0)

    def _relayout_history(self) -> None:
        """窗口或视口尺寸变化后重排已有消息。"""
        width = self._bubble_width()
        scroll = self.history.verticalScrollBar()
        at_bottom = scroll.value() >= scroll.maximum() - 2
        for index in range(self.history.count()):
            item = self.history.item(index)
            data = item.data(Qt.UserRole)
            if not data:
                continue
            widget = data["widget"]
            height = widget.compute_height(width)
            widget.setFixedWidth(width)
            item.setSizeHint(QSize(width, height))
        if at_bottom:
            self._scroll_timer.start(0)

    def _scroll_to_bottom(self) -> None:
        self.history.scrollToBottom()

    def closeEvent(self, event) -> None:
        worker = self._worker
        if worker is not None and not worker.isFinished():
            self._close_when_worker_stopped = True
            worker.requestInterruption()
            self.inputArea.set_stopping()
            self.statusLabel.setText("正在停止并退出…")
            event.ignore()
            return
        self._close_when_worker_stopped = False
        self._layout_timer.stop()
        self._scroll_timer.stop()
        self._titlebar_timer.stop()
        super().closeEvent(event)

    def eventFilter(self, watched, event) -> bool:
        if (
            watched is self.history.viewport()
            and event.type() == QEvent.Type.Resize
        ):
            self._layout_timer.start(0)
        return super().eventFilter(watched, event)

    def _bubble_width(self) -> int:
        viewport_w = self.history.viewport().width()
        if viewport_w <= 0:
            viewport_w = self.width()
        return max(
            USER_BUBBLE_MIN_WIDTH,
            viewport_w - HISTORY_VIEWPORT_RIGHT_MARGIN,
        )

    def _on_finished(self) -> None:
        self._remove_tool_statuses()

    def _on_failed(self, err: str) -> None:
        self._remove_tool_statuses()
        self._append_tool_status(f"出错：{err}")

    def _on_cancelled(self) -> None:
        """后台已确认取消后再展示停止结果。"""
        self._remove_tool_statuses()
        self._append_tool_status("已停止生成。")

    def _on_interrupt(self) -> None:
        """请求中断，但等线程真正退出后才允许下一轮。"""
        worker = self._worker
        if worker is not None and worker.isRunning():
            worker.requestInterruption()
            self.inputArea.set_stopping()
            self.statusLabel.setText("正在停止…")
            return
        self._set_busy(False)

    def _on_worker_finished(self, worker: ChatWorker) -> None:
        """QThread 退出后恢复输入并释放 Worker。"""
        if worker is not self._worker:
            worker.deleteLater()
            return
        should_close = self._close_when_worker_stopped
        self._close_when_worker_stopped = False
        self._worker = None
        self._set_busy(False)
        worker.deleteLater()
        if self.isActiveWindow():
            self.inputArea.focus_input()
        if should_close:
            self.close()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.inputArea.set_busy(busy)
        self.statusLabel.setText("小何正在输入…" if busy else "")

    def _append_tool_status(self, text: str) -> QListWidgetItem:
        return self._add_bubble(text, kind="tool")

    def _remove_tool_statuses(self) -> None:
        """回复完成前清除末尾的状态小字。"""
        for idx in range(self.history.count() - 1, -1, -1):
            item = self.history.item(idx)
            data = item.data(Qt.UserRole)
            if data and data.get("kind") == "tool":
                self.history.takeItem(idx)
            else:
                break
        self._activity_item = None
