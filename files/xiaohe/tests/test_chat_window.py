"""app.ui.chat_window 的单元测试（组件结构与尺寸规则）。"""
import os
import threading
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QListWidget  # noqa: E402

from app.ui.chat_window import (  # noqa: E402
    HISTORY_VIEWPORT_RIGHT_MARGIN,
    USER_BUBBLE_MIN_HEIGHT,
    USER_BUBBLE_MARGIN_BOTTOM,
    USER_BUBBLE_MARGIN_TOP,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    ChatWindow,
    _BubbleWidget,
)

_app = None


def _get_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


class TestBubbleWidget(unittest.TestCase):
    def test_user_bubble_object_name(self):
        _get_app()
        b = _BubbleWidget("hi", kind="user")
        self.assertEqual(b.label.objectName(), "userBubble")

    def test_user_bubble_text_is_vertically_centered(self):
        _get_app()
        b = _BubbleWidget("hi", kind="user")
        self.assertTrue(b.label.alignment() & Qt.AlignVCenter)
        self.assertEqual(b.label.minimumHeight(), USER_BUBBLE_MIN_HEIGHT)
        self.assertIn("line-height:100%", b.label.text())
        margins = b.layout().contentsMargins()
        self.assertEqual(margins.top(), USER_BUBBLE_MARGIN_TOP)
        self.assertEqual(margins.bottom(), USER_BUBBLE_MARGIN_BOTTOM)

    def test_assistant_bubble_object_name(self):
        _get_app()
        b = _BubbleWidget("hi", kind="assistant")
        self.assertEqual(b.label.objectName(), "assistantBubble")

    def test_tool_status_object_name(self):
        _get_app()
        b = _BubbleWidget("思考中", kind="tool")
        self.assertEqual(b.label.objectName(), "toolStatus")
        # 状态小字最小高 16px
        self.assertGreaterEqual(b.label.minimumHeight(), 16)


class TestChatWindow(unittest.TestCase):
    def test_window_size_and_title(self):
        _get_app()
        w = ChatWindow()
        self.assertEqual(w.width(), WINDOW_WIDTH)
        self.assertEqual(w.height(), WINDOW_HEIGHT)
        self.assertEqual(w.windowTitle(), "好课优选-小何")

    def test_component_tree(self):
        _get_app()
        w = ChatWindow()
        self.assertEqual(w.objectName(), "chatWindow")
        self.assertEqual(w.history.objectName(), "history")
        self.assertEqual(w.statusLabel.objectName(), "statusLabel")
        self.assertEqual(w.inputArea.objectName(), "chatInputArea")

    def test_history_no_horizontal_scrollbar(self):
        _get_app()
        w = ChatWindow()
        from PySide6.QtCore import Qt
        self.assertEqual(
            w.history.horizontalScrollBarPolicy(), Qt.ScrollBarAlwaysOff
        )
        self.assertEqual(
            w.history.verticalScrollMode(), QListWidget.ScrollPerPixel
        )

    def test_send_button_toggles_to_interrupt(self):
        _get_app()
        w = ChatWindow()
        self.assertEqual(w.inputArea.sendBtn.text(), "发送")
        w._set_busy(True)
        self.assertEqual(w.inputArea.sendBtn.text(), "打断")
        self.assertEqual(w.statusLabel.text(), "小何正在输入…")
        w._set_busy(False)
        self.assertEqual(w.inputArea.sendBtn.text(), "发送")
        self.assertEqual(w.statusLabel.text(), "")

    def test_input_focus_returns_after_worker_finishes(self):
        class ImmediateService:
            def stream(self, text, is_cancelled=None, on_activity=None):
                if on_activity:
                    on_activity("正在生成回复。")
                yield "完成"

        _get_app()
        w = ChatWindow(service=ImmediateService())
        w.show()
        w.activateWindow()
        w.inputArea.input.setFocus()
        _get_app().processEvents()
        self.assertTrue(w.inputArea.input.hasFocus())

        w._on_submit("测试焦点")
        deadline = time.monotonic() + 2
        while w._worker is not None and time.monotonic() < deadline:
            _get_app().processEvents()
            time.sleep(0.01)
        _get_app().processEvents()

        self.assertTrue(w.inputArea.input.hasFocus())
        w.close()

    def test_activity_bubble_updates_while_task_runs(self):
        class ActivityService:
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()

            def stream(self, text, is_cancelled=None, on_activity=None):
                if on_activity:
                    on_activity("正在读取文件：README.md。")
                self.entered.set()
                while not self.release.is_set():
                    time.sleep(0.01)
                yield "完成"

        _get_app()
        service = ActivityService()
        self.addCleanup(service.release.set)
        w = ChatWindow(service=service)
        w.show()
        w._on_submit("分析文件")
        self.assertTrue(service.entered.wait(2))
        _get_app().processEvents()

        widget = w._activity_item.data(Qt.UserRole)["widget"]
        self.assertEqual(widget.label.text(), "正在读取文件：README.md。")

        service.release.set()
        deadline = time.monotonic() + 2
        while w._worker is not None and time.monotonic() < deadline:
            _get_app().processEvents()
            time.sleep(0.01)
        _get_app().processEvents()
        self.assertIsNone(w._activity_item)
        w.close()

    def test_window_is_resizable(self):
        _get_app()
        w = ChatWindow()
        self.assertEqual(w.minimumWidth(), WINDOW_MIN_WIDTH)
        self.assertEqual(w.minimumHeight(), WINDOW_MIN_HEIGHT)
        w.resize(WINDOW_WIDTH + 180, WINDOW_HEIGHT + 120)
        self.assertEqual(w.width(), WINDOW_WIDTH + 180)
        self.assertEqual(w.height(), WINDOW_HEIGHT + 120)

    def test_assistant_label_expands_to_full_width(self):
        """助手气泡文字应填满当前可用宽度。"""
        _get_app()
        b = _BubbleWidget("长" * 200, kind="assistant")
        b.setFixedWidth(900)
        from PySide6.QtWidgets import QSizePolicy
        self.assertEqual(
            b.label.sizePolicy().horizontalPolicy(),
            QSizePolicy.Policy.Expanding,
        )

    def test_assistant_bubble_fills_viewport(self):
        """助手气泡只保留视口右侧 4px 安全边距。"""
        _get_app()
        w = ChatWindow()
        w.show()
        _get_app().processEvents()
        item = w._add_bubble("测试", kind="assistant")
        expected = w.history.viewport().width() - HISTORY_VIEWPORT_RIGHT_MARGIN
        self.assertEqual(item.sizeHint().width(), expected)
        w.close()

    def test_assistant_bubble_reflows_after_resize(self):
        _get_app()
        w = ChatWindow()
        w.show()
        _get_app().processEvents()
        item = w._add_bubble("长" * 300, kind="assistant")
        initial_width = item.sizeHint().width()

        w.resize(WINDOW_WIDTH + 160, WINDOW_HEIGHT)
        _get_app().processEvents()
        _get_app().processEvents()
        expected = w.history.viewport().width() - HISTORY_VIEWPORT_RIGHT_MARGIN
        self.assertGreater(expected, initial_width)
        self.assertEqual(item.sizeHint().width(), expected)
        w.close()

    def test_assistant_bubble_reflows_when_scrollbar_appears(self):
        _get_app()
        w = ChatWindow()
        w.show()
        _get_app().processEvents()
        item = w._add_bubble("短内容", kind="assistant")

        w._add_bubble("长内容\n" * 200, kind="assistant")
        _get_app().processEvents()
        _get_app().processEvents()

        self.assertTrue(w.history.verticalScrollBar().isVisible())
        expected = w.history.viewport().width() - HISTORY_VIEWPORT_RIGHT_MARGIN
        self.assertEqual(item.sizeHint().width(), expected)
        w.close()

    def test_native_titlebar_uses_content_theme(self):
        with patch("app.ui.chat_window.theme.apply_native_titlebar") as apply:
            _get_app()
            w = ChatWindow(dark=False)
            w.show()
            _get_app().processEvents()
            self.assertTrue(
                any(call.args[1] is False for call in apply.call_args_list)
            )
            w.close()

    def test_interrupt_keeps_window_busy_until_worker_exits(self):
        class BlockingService:
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()

            def stream(self, text, is_cancelled=None, on_activity=None):
                self.entered.set()
                while not self.release.is_set():
                    time.sleep(0.01)
                if is_cancelled and is_cancelled():
                    return
                yield "完成"

        _get_app()
        service = BlockingService()
        self.addCleanup(service.release.set)
        w = ChatWindow(service=service)
        w._on_submit("测试打断")
        self.assertTrue(service.entered.wait(2))

        w._on_interrupt()
        self.assertEqual(w.inputArea.sendBtn.text(), "停止中…")
        self.assertFalse(w.inputArea.input.isEnabled())

        service.release.set()
        deadline = time.monotonic() + 2
        while w._worker is not None and time.monotonic() < deadline:
            _get_app().processEvents()
            time.sleep(0.01)
        _get_app().processEvents()

        self.assertIsNone(w._worker)
        self.assertEqual(w.inputArea.sendBtn.text(), "发送")
        self.assertTrue(w.inputArea.input.isEnabled())

    def test_close_waits_for_running_worker(self):
        class BlockingService:
            def __init__(self):
                self.entered = threading.Event()
                self.release = threading.Event()

            def stream(self, text, is_cancelled=None, on_activity=None):
                self.entered.set()
                while not self.release.is_set():
                    time.sleep(0.01)
                if is_cancelled and is_cancelled():
                    return
                yield "完成"

        _get_app()
        service = BlockingService()
        self.addCleanup(service.release.set)
        w = ChatWindow(service=service)
        w.show()
        w._on_submit("测试关闭")
        self.assertTrue(service.entered.wait(2))
        worker = w._worker

        self.assertFalse(w.close())
        self.assertTrue(w.isVisible())
        self.assertTrue(worker.isInterruptionRequested())

        service.release.set()
        deadline = time.monotonic() + 2
        while w.isVisible() and time.monotonic() < deadline:
            _get_app().processEvents()
            time.sleep(0.01)
        _get_app().processEvents()
        self.assertFalse(w.isVisible())


if __name__ == "__main__":
    unittest.main()
