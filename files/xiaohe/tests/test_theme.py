"""app.ui.theme 的单元测试。"""
import unittest

from app.ui import theme


class TestTheme(unittest.TestCase):
    def test_light_theme_key_values(self):
        t = theme.LIGHT
        self.assertEqual(t["window_bg"], "#F5F6FA")
        self.assertEqual(t["user_bg"], "#E8EAEF")
        self.assertEqual(t["user_fg"], "#1F2329")
        self.assertEqual(t["user_radius"], "5px")
        self.assertEqual(t["user_padding"], "3px 8px")
        self.assertEqual(t["send_bg"], "#0078D4")
        self.assertEqual(t["combo_hover_bg"], "#D8DCE5")

    def test_dark_theme_key_values(self):
        d = theme.DARK
        self.assertEqual(d["window_bg"], "#1E1E1E")
        self.assertEqual(d["user_bg"], "#383838")
        self.assertEqual(d["user_fg"], "#FFFFFF")
        self.assertEqual(d["assistant_fg"], "#E8E8E8")
        self.assertEqual(d["combo_hover_bg"], "#4E4E52")

    def test_get_theme(self):
        self.assertIs(theme.get_theme(True), theme.DARK)
        self.assertIs(theme.get_theme(False), theme.LIGHT)

    def test_accent_hover_lighten_12(self):
        # #0078D4 亮12% => (0,120,212) -> 加 (255-*) * 0.12
        r = round(0 + 255 * 0.12)  # 31
        g = round(120 + 135 * 0.12)  # 136
        b = round(212 + 43 * 0.12)  # 217
        self.assertEqual(theme.accent_hover(), "#{:02X}{:02X}{:02X}".format(r, g, b))

    def test_accent_pressed_darken_20(self):
        r = round(0 * 0.8)
        g = round(120 * 0.8)
        b = round(212 * 0.8)
        self.assertEqual(theme.accent_pressed(), "#{:02X}{:02X}{:02X}".format(r, g, b))


if __name__ == "__main__":
    unittest.main()
