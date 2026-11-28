"""agent/tools/system_info.py：查看系统信息工具（只读，安全）。"""
from __future__ import annotations

import os
import platform
import sys

NAME = "system_info"
DESCRIPTION = "查看当前系统的信息（操作系统、Python 版本、CPU、内存等）。执行脚本类工具前建议先调用本工具了解环境。"
PARAMETERS = {"type": "object", "properties": {}}


def run(**_kwargs) -> str:
    """返回系统环境信息摘要。"""
    lines = [
        f"操作系统：{platform.system()} {platform.release()}",
        f"机器架构：{platform.machine()}",
        f"处理器：{platform.processor() or '未知'}",
        f"Python 版本：{sys.version.split()[0]}",
        f"Python 解释器：{sys.executable}",
        f"当前用户名：{os.environ.get('USERNAME', os.environ.get('USER', '未知'))}",
        f"当前工作目录：{os.getcwd()}",
        f"系统盘：{os.environ.get('SystemDrive', 'C:')}",
    ]
    return "\n".join(lines)
