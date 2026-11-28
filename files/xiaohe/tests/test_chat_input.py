"""app.ui.chat_input 的单元测试（回车发送 / Shift+Enter 换行）。"""
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt, QEvent  # noqa: E402
from PySide6.QtGui import QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.ui.chat_input import ChatInputArea  # noqa: E402

_app = None


def _get_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def _key_event(key, modifiers=Qt.NoModifier):
    return QKeyEvent(QEvent.Type.KeyPress, key, modifiers)


class TestChatInputArea(unittest.TestCase):
    def setUp(self):
        _get_app()
        self.area = ChatInputArea()
        self.submitted = []
        self.area.submitted.connect(lambda t: self.submitted.append(t))

    def test_enter_submits_text(self):
        self.area.input.setPlainText("你好")
        event = _key_event(Qt.Key_Return)
        # 事件过滤器会拦截并提交
        handled = self.area.eventFilter(self.area.input, event)
        self.assertTrue(handled)
        self.assertEqual(self.submitted, ["你好"])

    def test_shift_enter_does_not_submit(self):
        self.area.input.setPlainText("你好")
        event = _key_event(Qt.Key_Return, Qt.ShiftModifier)
        handled = self.area.eventFilter(self.area.input, event)
        self.assertFalse(handled)  # 交给默认处理（换行）
        self.assertEqual(self.submitted, [])

    def test_empty_input_does_not_submit(self):
        self.area.input.setPlainText("   ")
        event = _key_event(Qt.Key_Return)
        self.area.eventFilter(self.area.input, event)
        self.assertEqual(self.submitted, [])

    def test_stopping_state_keeps_input_disabled(self):
        self.area.set_stopping()
        self.assertTrue(self.area.input.isEnabled() is False)
        self.assertEqual(self.area.sendBtn.text(), "停止中…")


if __name__ == "__main__":
    unittest.main()
