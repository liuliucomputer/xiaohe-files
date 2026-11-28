"""app.ui.markdown 的单元测试。"""
import unittest

from app.ui import markdown


class TestMarkdownToHtml(unittest.TestCase):
    def test_paragraph(self):
        html = markdown.to_html("你好")
        self.assertIn("你好", html)
        self.assertIn("<p", html)

    def test_heading(self):
        html = markdown.to_html("# 标题")
        self.assertIn("<h1", html)
        self.assertIn("标题", html)

    def test_unordered_list(self):
        html = markdown.to_html("- 甲\n- 乙")
        self.assertIn("<ul", html)
        self.assertIn("<li", html)
        self.assertIn("甲", html)
        self.assertIn("乙", html)

    def test_ordered_list(self):
        html = markdown.to_html("1. 一\n2. 二")
        self.assertIn("<ol", html)
        self.assertIn("一", html)

    def test_code_block(self):
        html = markdown.to_html("```python\nprint(1)\n```")
        self.assertIn("<code", html)
        self.assertIn("print(1)", html)

    def test_inline_code(self):
        html = markdown.to_html("使用 `foo()` 函数")
        self.assertIn("<code>foo()</code>", html)

    def test_bold_and_italic(self):
        html = markdown.to_html("**粗** 和 *斜*")
        self.assertIn("<strong>粗</strong>", html)
        self.assertIn("<em>斜</em>", html)

    def test_wraps_with_line_height_style(self):
        """正文字号 14px，行高 160%。"""
        html = markdown.to_html("正文")
        self.assertIn("line-height:160%", html)

    def test_heading_spacing(self):
        """标题行高 125%、上方 14px、下方 6px。"""
        html = markdown.to_html("# 标题")
        self.assertIn("line-height:125%", html)
        self.assertIn("margin-top:14px", html)
        self.assertIn("margin-bottom:6px", html)

    def test_custom_line_height(self):
        html = markdown.to_html("紧凑文本", line_height=100)
        self.assertIn("line-height:100%", html)


if __name__ == "__main__":
    unittest.main()
