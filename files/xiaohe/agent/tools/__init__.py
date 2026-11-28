"""agent/tools/__init__.py：工具装配。

build_tool_registry 把所有内置工具注册进 ToolRegistry。
"""
from __future__ import annotations

from functools import partial

from agent.tools.registry import ToolRegistry
from agent.tools import (
    read_file,
    write_file,
    get_user_info,
    save_user_info,
    system_info,
    execute_python,
    execute_powershell,
)


def build_tool_registry(long_term_memory=None, file_roots=None) -> ToolRegistry:
    """装配工具注册表。

    参数：
        long_term_memory: LongTermMemory 实例；用户数据工具依赖它。
        file_roots: 文件工具允许访问的目录；缺省为当前工作目录。
    """
    reg = ToolRegistry()

    # 只读/安全工具
    reg.register(
        system_info.NAME, system_info.DESCRIPTION, system_info.PARAMETERS,
        fn=system_info.run,
    )
    reg.register(
        read_file.NAME, read_file.DESCRIPTION, read_file.PARAMETERS,
        fn=partial(read_file.run, allowed_roots=file_roots),
    )
    # 写文件：危险操作，需确认
    reg.register(
        write_file.NAME, write_file.DESCRIPTION, write_file.PARAMETERS,
        fn=partial(write_file.run, allowed_roots=file_roots),
        needs_confirmation=True,
    )
    # 用户数据工具绑定长期记忆
    reg.register(
        get_user_info.NAME, get_user_info.DESCRIPTION, get_user_info.PARAMETERS,
        fn=partial(get_user_info.run, memory=long_term_memory),
    )
    reg.register(
        save_user_info.NAME, save_user_info.DESCRIPTION,
        save_user_info.PARAMETERS,
        fn=partial(save_user_info.run, memory=long_term_memory),
    )
    # 脚本工具：危险操作需确认；forbidden 直接拒绝
    reg.register(
        execute_python.NAME, execute_python.DESCRIPTION,
        execute_python.PARAMETERS,
        fn=execute_python.run,
        needs_confirmation=execute_python.needs_confirmation,
    )
    reg.register(
        execute_powershell.NAME, execute_powershell.DESCRIPTION,
        execute_powershell.PARAMETERS,
        fn=execute_powershell.run,
        needs_confirmation=execute_powershell.needs_confirmation,
        forbidden_checker=execute_powershell.is_forbidden,
    )

    return reg
