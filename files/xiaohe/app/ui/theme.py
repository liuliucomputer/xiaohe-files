"""app/ui/theme.py：主题与配色常量（浅色 / 深色）。

按界面规格精确配色，所有颜色、字号、圆角、间距在此集中定义，
供 ChatWindow / 气泡组件与 QSS 共用，禁止在其它模块散落魔法值。
"""
from __future__ import annotations

import os

# 全局字体栈（规格：Microsoft YaHei UI 优先）
FONT_FAMILY = '"Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif'

# 正文字号
BODY_FONT_PX = 14
# 状态小字
STATUS_FONT_PX = 11
# 状态标签
STATUS_LABEL_PX = 12
# 按钮 / 下拉字号
CONTROL_FONT_PX = 10

# 强调色（真实应用跟随系统强调色；此处为默认值 #0078D4）
ACCENT = "#0078D4"


def _lighten(hex_color: str, factor: float) -> str:
    """按比例向白色方向混合，factor ∈ [0,1]。"""
    c = hex_color.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    r = round(r + (255 - r) * factor)
    g = round(g + (255 - g) * factor)
    b = round(b + (255 - b) * factor)
    return "#{:02X}{:02X}{:02X}".format(r, g, b)


def _darken(hex_color: str, factor: float) -> str:
    """按比例向黑色方向混合，factor ∈ [0,1]。"""
    c = hex_color.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    r = round(r * (1 - factor))
    g = round(g * (1 - factor))
    b = round(b * (1 - factor))
    return "#{:02X}{:02X}{:02X}".format(r, g, b)


def accent_hover() -> str:
    """强调色 hover：变亮 12%。"""
    return _lighten(ACCENT, 0.12)


def accent_pressed() -> str:
    """强调色 pressed：变暗 20%。"""
    return _darken(ACCENT, 0.20)


# 主题配色表（精确对齐规格第二节）
LIGHT = {
    "window_bg": "#F5F6FA",
    "history_bg": "#F5F6FA",
    "titlebar_border": "#D8DCE5",
    "user_bg": "#E8EAEF",
    "user_fg": "#1F2329",
    "user_radius": "5px",
    "user_padding": "3px 8px",
    "assistant_fg": "#1F2329",
    "assistant_padding": "6px 4px",
    "status_small_fg": "#8A8F99",
    "input_frame_bg": "#FFFFFF",
    "input_frame_border": "1px solid #D8DCE5",
    "input_frame_radius": "4px",
    "input_bg": "#FFFFFF",
    "input_fg": "#1F2329",
    "input_padding": "8px",
    "send_bg": "#0078D4",
    "send_fg": "#FFFFFF",
    "send_radius": "2px",
    "send_padding": "2px 12px",
    "send_min_h": "16px",
    "combo_bg": "#E8EAEF",
    "combo_fg": "#1F2329",
    "combo_radius": "2px",
    "combo_padding": "2px 8px",
    "combo_min_h": "16px",
    "combo_hover_bg": "#D8DCE5",
    "combo_disabled_bg": "#F0F1F5",
    "combo_disabled_fg": "#B0B4BD",
    "combo_popup_bg": "#FFFFFF",
    "combo_selected_bg": "#E8EAEF",
    "combo_selected_fg": "#1F2329",
    "status_label_fg": "#8A8F99",
}

DARK = {
    "window_bg": "#1E1E1E",
    "history_bg": "#1E1E1E",
    "titlebar_border": "#3E3E42",
    "user_bg": "#383838",
    "user_fg": "#FFFFFF",
    "user_radius": "5px",
    "user_padding": "3px 8px",
    "assistant_fg": "#E8E8E8",
    "assistant_padding": "6px 4px",
    "status_small_fg": "#9A9A9A",
    "input_frame_bg": "#2D2D30",
    "input_frame_border": "1px solid #3E3E42",
    "input_frame_radius": "4px",
    "input_bg": "#2D2D30",
    "input_fg": "#E8E8E8",
    "input_padding": "8px",
    "send_bg": "#0078D4",
    "send_fg": "#FFFFFF",
    "send_radius": "2px",
    "send_padding": "2px 12px",
    "send_min_h": "16px",
    "combo_bg": "#3E3E42",
    "combo_fg": "#BBBBBB",
    "combo_radius": "2px",
    "combo_padding": "2px 8px",
    "combo_min_h": "16px",
    "combo_hover_bg": "#4E4E52",
    "combo_hover_fg": "#FFFFFF",
    "combo_disabled_bg": "#2D2D30",
    "combo_disabled_fg": "#666666",
    "combo_popup_bg": "#2D2D30",
    "combo_selected_bg": "#3E3E42",
    "combo_selected_fg": "#FFFFFF",
    "status_label_fg": "#9A9A9A",
}


def get_theme(dark: bool) -> dict:
    """按是否深色返回对应配色表。"""
    return DARK if dark else LIGHT


def apply_native_titlebar(window, dark: bool) -> None:
    """让 Windows 原生标题栏与当前 Qt 内容主题一致。"""
    if os.name != "nt":
        return
    try:
        import ctypes

        hwnd = int(window.winId())
        dwmapi = ctypes.windll.dwmapi
        dwm_set = dwmapi.DwmSetWindowAttribute
        dwm_set.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint,
            ctypes.c_void_p,
            ctypes.c_uint,
        ]
        dwm_set.restype = ctypes.c_long

        enabled = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):
            if dwm_set(
                ctypes.c_void_p(hwnd),
                attribute,
                ctypes.byref(enabled),
                ctypes.sizeof(enabled),
            ) == 0:
                break

        palette = get_theme(dark)
        for attribute, color in (
            (35, palette["window_bg"]),
            (36, palette["assistant_fg"]),
            (37, palette["titlebar_border"]),
        ):
            value = ctypes.c_uint(_colorref(color))
            dwm_set(
                ctypes.c_void_p(hwnd),
                attribute,
                ctypes.byref(value),
                ctypes.sizeof(value),
            )

        set_window_pos = ctypes.windll.user32.SetWindowPos
        set_window_pos.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        set_window_pos(
            ctypes.c_void_p(hwnd),
            None,
            0,
            0,
            0,
            0,
            0x0001 | 0x0002 | 0x0004 | 0x0020,
        )
    except Exception:  # noqa: BLE001 —— 原生标题栏不可用时应静默降级
        return


def _colorref(hex_color: str) -> int:
    """把 #RRGGBB 转为 Windows COLORREF 的 BGR 整数。"""
    value = hex_color.lstrip("#")
    red = int(value[0:2], 16)
    green = int(value[2:4], 16)
    blue = int(value[4:6], 16)
    return red | (green << 8) | (blue << 16)
