"""scripts/chat_ui.py：聊天窗口启动入口（接入真实大模型）。

装配链路：.env 加载 -> DeepSeekProvider -> ShortTermMemory -> ChatService
          -> ChatWindow。

运行：
    .venv/Scripts/python.exe scripts/chat_ui.py [--dark]
"""
from __future__ import annotations

import argparse
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from core.env import load_env      # noqa: E402
from core import config            # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from abilities.llm.deepseek import DeepSeekProvider  # noqa: E402
from services.chat_service import ChatService        # noqa: E402
from services.memory_service import LongTermMemory, ShortTermMemory  # noqa: E402
from agent.tools import build_tool_registry          # noqa: E402
from agent.prompts import build_system_prompt        # noqa: E402
from app.ui.chat_window import ChatWindow            # noqa: E402

MEMORY_DB = os.path.join(_PROJECT_ROOT, "xiaohe_memory.db")


def _build_service() -> ChatService:
    load_env(os.path.join(_PROJECT_ROOT, ".env"))
    model_cfg = config.model_config()
    if not model_cfg["api_key"]:
        print("警告：缺少模型 API Key，请配置 config/xiaohe_models.json 或 .env。")

    # 长期记忆（SQLite）
    long_term = LongTermMemory(MEMORY_DB)
    # 系统提示词注入长期记忆上下文
    system_prompt = build_system_prompt(long_term.get_context())

    registry = build_tool_registry(
        long_term_memory=long_term,
        file_roots=[_PROJECT_ROOT],
    )
    memory = ShortTermMemory(system_prompt=system_prompt)
    provider = DeepSeekProvider(
        api_key=model_cfg["api_key"],
        base_url=model_cfg["base_url"],
        model=model_cfg["model"],
    )

    return ChatService(llm=provider, memory=memory, registry=registry)


def main() -> None:
    parser = argparse.ArgumentParser(description="小何聊天窗口")
    parser.add_argument("--dark", action="store_true", help="使用深色主题")
    args = parser.parse_args()

    service = _build_service()
    app = QApplication(sys.argv)
    window = ChatWindow(service=service, dark=args.dark)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
