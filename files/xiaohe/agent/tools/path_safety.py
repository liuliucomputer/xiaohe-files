"""文件工具共用的目录与敏感文件边界。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable, List, Union


PathLike = Union[str, os.PathLike]

_SENSITIVE_NAMES = {
    ".env",
    ".netrc",
    "credentials",
    "id_rsa",
    "id_ed25519",
    "xiaohe_mcp.json",
    "xiaohe_models.json",
    "xiaohe_memory.db",
}
_SENSITIVE_SUFFIXES = {".key", ".pem", ".pfx", ".p12"}
_SENSITIVE_DIRS = {".git", ".ssh", ".aws", ".gnupg"}


def normalize_roots(
    allowed_roots: Union[PathLike, Iterable[PathLike], None],
) -> List[Path]:
    """规范化允许目录；未指定时只允许当前工作目录。"""
    if allowed_roots is None:
        roots = [Path.cwd()]
    elif isinstance(allowed_roots, (str, os.PathLike)):
        roots = [Path(allowed_roots)]
    else:
        roots = [Path(root) for root in allowed_roots]
    return [root.expanduser().resolve(strict=False) for root in roots]


def resolve_allowed_path(
    path: PathLike,
    allowed_roots: Union[PathLike, Iterable[PathLike], None],
    *,
    must_exist: bool,
) -> Path:
    """解析路径，并确认它位于允许目录内且不是敏感文件。"""
    target = Path(path).expanduser().resolve(strict=must_exist)
    roots = normalize_roots(allowed_roots)
    if not any(target == root or target.is_relative_to(root) for root in roots):
        raise PermissionError("路径不在允许目录内")
    if is_sensitive_path(target):
        raise PermissionError("拒绝访问敏感文件")
    return target


def is_sensitive_path(path: Path) -> bool:
    """识别不应交给模型的常见密钥、凭据与私人数据文件。"""
    name = path.name.lower()
    if name in _SENSITIVE_NAMES or name.startswith(".env."):
        return True
    if path.suffix.lower() in _SENSITIVE_SUFFIXES:
        return True
    return any(part.lower() in _SENSITIVE_DIRS for part in path.parts)
