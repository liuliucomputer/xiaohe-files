"""core/env.py：.env 文件读取与写入。

把 .env 中的键值对解析后写入 os.environ（文件值优先于已有环境变量）。
仅处理 `KEY=VALUE` 与 `#` 注释行；不做类型推断，所有值保持字符串。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional


def load_env(path: Optional[str] = None) -> None:
    """解析 .env 文件并把键值写入 os.environ（文件值优先）。

    参数：
        path: .env 文件路径；缺省时为 None，表示不读任何文件。
    行为：
        - 文件不存在时静默返回，不抛异常。
        - 跳过空行与以 `#` 开头的注释行。
        - `KEY=VALUE` 形式写入 os.environ；若已存在同名环境变量，文件值覆盖之。
        - 行内 `# 注释`（值后带空格再接 `#`）会被剥离。
    """
    if not path:
        return
    p = Path(path)
    if not p.is_file():
        return
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        # 剥离行内注释（值后空格 + # 视为注释）
        if " #" in line:
            line = line.split(" #", 1)[0].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        os.environ[key] = value
