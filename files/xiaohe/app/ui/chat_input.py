"""app/ui/chat_input.py：复合输入框。

多行输入 + 权限下拉 + 发送/打断二合一按钮。
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from app.ui import theme

INPUT_PLACEHOLDER = "输入消息，回车发送，Shift+Enter 换行…"


class ChatInputArea(QFrame):
    """输入区：输入框 + 按钮行（权限下拉 + 发送按钮）。"""

    # 用户提交（发送）信号：携带输入文本
    submitted = Signal(str)
    # 打断信号
    interrupted = Signal()
    # 权限切换信号：携带是否完全访问
    permission_changed = Signal(bool)

    def __init__(self, parent=None, dark: bool = False):
        super().__init__(parent)
        self.setObjectName("chatInputArea")
        self._dark = dark
        self._busy = False
        self._build_ui()
        self._apply_style()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        # 输入框
        self.input = QPlainTextEdit(self)
        self.input.setObjectName("input")
        self.input.setMaximumHeight(80)
        self.input.setPlaceholderText(INPUT_PLACEHOLDER)

        # 按钮行（右对齐）
        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.setSpacing(8)
        btn_row.addStretch(1)

        # 权限下拉
        self.permissionCombo = QComboBox(self)
        self.permissionCombo.setObjectName("permissionCombo")
        self.permissionCombo.addItems(["请求批准", "完全访问"])

        # 发送按钮
        self.sendBtn = QPushButton("发送", self)
        self.sendBtn.setObjectName("sendBtn")

        btn_row.addWidget(self.permissionCombo)
        btn_row.addWidget(self.sendBtn)

        layout.addWidget(self.input)
        layout.addLayout(btn_row)

        self._connect()

    def _connect(self) -> None:
        self.sendBtn.clicked.connect(self._on_send_clicked)
        # 安装事件过滤器拦截输入框的 Enter / Shift+Enter
        self.input.installEventFilter(self)
        # 权限切换
        self.permissionCombo.currentIndexChanged.connect(self._on_permission)

    def _on_permission(self, index: int) -> None:
        self.permission_changed.emit(index == 1)  # 1 = 完全访问

    def eventFilter(self, obj, event) -> bool:
        if obj is self.input and event.type() == event.Type.KeyPress:
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                if event.modifiers() & Qt.ShiftModifier:
                    # Shift+Enter 换行（交给默认处理）
                    return False
                # Enter 发送
                if self._busy:
                    self.interrupted.emit()
                else:
                    text = self.input.toPlainText()
                    if text.strip():
                        self.submitted.emit(text)
                return True  # 消费该事件，阻止 QPlainTextEdit 插入换行
        return super().eventFilter(obj, event)

    def _on_send_clicked(self) -> None:
        if self._busy:
            self.interrupted.emit()
        else:
            text = self.input.toPlainText()
            if text.strip():
                self.submitted.emit(text)

    def clear_input(self) -> None:
        self.input.clear()

    def set_busy(self, busy: bool) -> None:
        """切换「发送/打断」二合一按钮与输入禁用态。"""
        self._busy = busy
        self.input.setDisabled(busy)
        self.permissionCombo.setDisabled(busy)
        self.sendBtn.setDisabled(False)
        self.sendBtn.setText("打断" if busy else "发送")

    def set_stopping(self) -> None:
        """显示停止中状态，直到后台线程真正退出。"""
        self._busy = True
        self.input.setDisabled(True)
        self.permissionCombo.setDisabled(True)
        self.sendBtn.setDisabled(True)
        self.sendBtn.setText("停止中…")

    def focus_input(self) -> None:
        """把键盘焦点放回可用输入框。"""
        if self.input.isEnabled():
            self.input.setFocus(Qt.OtherFocusReason)

    def permission_text(self) -> str:
        return self.permissionCombo.currentText()

    def _apply_style(self) -> None:
        t = theme.get_theme(self._dark)
        self.setStyleSheet(
            f"""
            QFrame#chatInputArea {{
                background: {t['input_frame_bg']};
                border: {t['input_frame_border']};
                border-radius: {t['input_frame_radius']};
            }}
            QPlainTextEdit#input {{
                background: {t['input_bg']};
                color: {t['input_fg']};
                padding: {t['input_padding']};
                border: none;
                font-family: {theme.FONT_FAMILY};
                font-size: {theme.BODY_FONT_PX}px;
            }}
            QPushButton#sendBtn {{
                background: {t['send_bg']};
                color: {t['send_fg']};
                border-radius: {t['send_radius']};
                padding: {t['send_padding']};
                font-size: {theme.CONTROL_FONT_PX}px;
                min-height: {t['send_min_h']};
                border: none;
            }}
            QPushButton#sendBtn:hover {{
                background: {theme.accent_hover()};
            }}
            QPushButton#sendBtn:pressed {{
                background: {theme.accent_pressed()};
            }}
            QComboBox#permissionCombo {{
                background: {t['combo_bg']};
                color: {t['combo_fg']};
                border-radius: {t['combo_radius']};
                padding: {t['combo_padding']};
                font-size: {theme.CONTROL_FONT_PX}px;
                min-height: {t['combo_min_h']};
                border: none;
            }}
            QComboBox#permissionCombo:hover {{
                background: {t['combo_hover_bg']};
            }}
            QComboBox#permissionCombo:disabled {{
                background: {t['combo_disabled_bg']};
                color: {t['combo_disabled_fg']};
            }}
            QComboBox#permissionCombo QAbstractItemView {{
                background: {t['combo_popup_bg']};
                color: {t['combo_fg']};
                selection-background-color: {t['combo_selected_bg']};
                selection-color: {t['combo_selected_fg']};
            }}
            """
        )
