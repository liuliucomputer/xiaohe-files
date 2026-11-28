"""scripts/chat_cli.py：命令行连续对话测试入口（最小验证）。

用于在 GUI 尚未实现前，验证「文字连续对话」链路：
    .env 加载 -> config 读取 -> DeepSeekProvider -> ShortTermMemory 多轮循环。

使用方式：
    双击「小何连续对话.bat」或运行
    .venv/Scripts/python.exe scripts/chat_cli.py
"""
from __future__ import annotations

import os
import sys

# 保证可从项目根目录任意位置运行
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from core.env import load_env          # noqa: E402
from core import config                # noqa: E402
from abilities.llm.deepseek import DeepSeekProvider  # noqa: E402
from services.memory_service import ShortTermMemory  # noqa: E402


SYSTEM_PROMPT = "你是「小何」，一个友好的智能助手。请用简洁、准确的中文回答问题。"


def main() -> None:
    load_env(os.path.join(_PROJECT_ROOT, ".env"))
    model_cfg = config.model_config()

    if not model_cfg["api_key"]:
        print("错误：缺少模型 API Key，请配置 config/xiaohe_models.json 或 .env。")
        sys.exit(1)

    provider = DeepSeekProvider(
        api_key=model_cfg["api_key"],
        base_url=model_cfg["base_url"],
        model=model_cfg["model"],
    )
    memory = ShortTermMemory(system_prompt=SYSTEM_PROMPT)

    print("=" * 48)
    print("小何 · 连续对话测试（输入 quit / 退出 结束）")
    print("模型：", model_cfg["model"])
    print("=" * 48)

    while True:
        try:
            user_input = input("\n你：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n再见！")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "退出", "再见"):
            print("小何：再见！")
            break

        memory.add_user(user_input)
        print("小何：", end="", flush=True)

        reply_parts = []
        try:
            for chunk in provider.stream(memory.messages()):
                print(chunk, end="", flush=True)
                reply_parts.append(chunk)
        except Exception as exc:  # noqa: BLE001 —— 交互式入口需兜底展示错误
            print(f"\n[出错了] {exc}")
            memory.clear()
            continue

        print()
        memory.add_assistant("".join(reply_parts))


if __name__ == "__main__":
    main()
