"""Windows 桌面启动器：兼容 .env 与用户级环境变量。"""
from __future__ import annotations

import os
import sys
from pathlib import Path


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from core.env import load_env  # noqa: E402
from core import config        # noqa: E402


def _read_user_environment(name: str) -> str:
    """读取当前 Windows 用户级环境变量。"""
    if os.name != "nt":
        return ""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            value, _ = winreg.QueryValueEx(key, name)
        return str(value) if value else ""
    except OSError:
        return ""


def load_user_key(name: str = "DEEPSEEK_API_KEY") -> bool:
    """确保进程内存在用户级 API Key。"""
    load_env(str(_PROJECT_ROOT / ".env"))
    if os.environ.get(name):
        return True
    value = _read_user_environment(name)
    if not value:
        return False
    os.environ[name] = value
    return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    load_env(str(_PROJECT_ROOT / ".env"))
    if not config.load_models() and not load_user_key():
        print("未找到模型 API Key。")
        print("请在 config/xiaohe_models.json、Windows 用户环境变量或 .env 中配置后重试。")
        return 1

    from scripts.chat_ui import main as chat_main

    chat_main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
