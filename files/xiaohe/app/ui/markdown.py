"""app/ui/markdown.py：Markdown -> HTML 渲染。

把助手/用户消息中的 Markdown 转换为带精确排版的 HTML（供 QLabel 富文本使用）。
排版数值精确对齐界面规格第四节：
    - 正文：行高 160%，段落上下间距 7px（首段上 0、末段下 0）
    - 标题：行高 125%，标题上方 14px、下方 6px
    - 列表：行高 160%，列表项上下间距 4px
"""
from __future__ import annotations

import re

# 正文字号（与主题一致）
BODY_PX = 14


def _escape(text: str) -> str:
    """转义 HTML 特殊字符。"""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _inline(text: str) -> str:
    """处理行内 Markdown：行内代码、加粗、斜体。"""
    # 行内代码
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # 加粗
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    # 斜体
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def _render_inline(text: str) -> str:
    return _inline(_escape(text))


def to_html(markdown_text: str, *, line_height: int = 160) -> str:
    """将 Markdown 文本转换为带精确排版的 HTML 片段。

    支持：标题（#~######）、无序列表（-）、有序列表（1.）、代码块（```）、
    段落、行内代码/加粗/斜体。
    """
    lines = markdown_text.split("\n")
    out: list[str] = []
    i = 0
    n = len(lines)

    # 段落间距控制：跟踪是否已有段落，用于首段上 0 / 段间 7px
    block_index = 0

    def paragraph_css() -> str:
        nonlocal block_index
        margin_top = "0" if block_index == 0 else "7px"
        block_index += 1
        return (
            f"margin-top:{margin_top};margin-bottom:0;"
            f"line-height:{line_height}%;font-size:{BODY_PX}px;"
        )

    while i < n:
        line = lines[i]

        # 代码块
        if line.strip().startswith("```"):
            code_lines = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # 跳过结束 ```
            code = "\n".join(code_lines)
            css = paragraph_css()
            block = (
                f'<pre style="{css}background:#F0F1F5;padding:8px;'
                f'font-family:Consolas,monospace;font-size:13px;'
                f'overflow-x:auto;">'
                f'<code>{_escape(code)}</code></pre>'
            )
            out.append(block)
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            level = len(m.group(1))
            content = _render_inline(m.group(2))
            css = (
                f"line-height:125%;margin-top:14px;margin-bottom:6px;"
                f"font-size:{max(BODY_PX + (6 - max(level, 3)) * 2, BODY_PX)}px;"
                f"font-weight:bold;"
            )
            out.append(f'<h{level} style="{css}">{content}</h{level}>')
            block_index += 1
            i += 1
            continue

        # 无序列表
        if re.match(r"^\s*[-*]\s+", line):
            items = []
            while i < n and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(_render_inline(re.sub(r"^\s*[-*]\s+", "", lines[i])))
                i += 1
            li_css = (
                f"line-height:{line_height}%;"
                "margin-top:4px;margin-bottom:4px;"
            )
            body = "".join(f'<li style="{li_css}">{it}</li>' for it in items)
            out.append(f'<ul style="{paragraph_css()}">{body}</ul>')
            continue

        # 有序列表
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(_render_inline(re.sub(r"^\s*\d+\.\s+", "", lines[i])))
                i += 1
            li_css = (
                f"line-height:{line_height}%;"
                "margin-top:4px;margin-bottom:4px;"
            )
            body = "".join(f'<li style="{li_css}">{it}</li>' for it in items)
            out.append(f'<ol style="{paragraph_css()}">{body}</ol>')
            continue

        # 空行：跳过（段落间距由 CSS 控制）
        if not line.strip():
            i += 1
            continue

        # 普通段落
        content = _render_inline(line.strip())
        out.append(f'<p style="{paragraph_css()}">{content}</p>')
        i += 1

    return "".join(out)


def to_plain_text(markdown_text: str) -> str:
    """提取纯文本（用于状态小字等无需富文本的场景）。"""
    # 简单去除代码围栏与标题符号，保留可读文本
    text = re.sub(r"```[a-zA-Z]*\n?", "", markdown_text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^[-*]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\d+\.\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[`*]", "", text)
    return text.strip()
