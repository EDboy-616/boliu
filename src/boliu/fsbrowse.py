"""本地目录浏览：供前端图形化选择文件夹（选目录/另存为共用）。

只列目录名，不读文件内容；过滤隐藏 / 系统目录；路径为空时返回盘符与常用目录。
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

_HIDDEN_FLAG = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0)
# st_file_attributes 是 Windows 独有属性；其他平台以点开头即视为隐藏
_HAS_WIN_ATTRS = hasattr(os.stat_result, "st_file_attributes")


def _visible_dir(entry: os.DirEntry) -> bool:
    if entry.name.startswith((".", "$")):
        return False
    if not _HAS_WIN_ATTRS:
        return True
    try:
        return not (entry.stat().st_file_attributes & _HIDDEN_FLAG)
    except OSError:
        return False


def list_drives() -> list[str]:
    drives = []
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        p = f"{letter}:\\"
        if Path(p).exists():
            drives.append(p)
    return drives


def _common_dirs() -> dict:
    home = Path.home()
    return {
        "home": str(home),
        "desktop": str(home / "Desktop"),
        "downloads": str(home / "Downloads"),
    }


def list_dirs(path: str) -> dict:
    """列出目录下的子目录；path 为空时返回盘符与常用目录入口。"""
    if not path or not path.strip():
        return {
            "path": "",
            "parent": None,
            "dirs": list_drives(),
            "error": None,
            **_common_dirs(),
        }
    p = Path(path)
    if not p.exists() or not p.is_dir():
        return {"path": str(path), "parent": None, "dirs": [], "error": "目录不存在", **_common_dirs()}
    try:
        dirs = sorted(
            (e.name for e in os.scandir(p) if e.is_dir() and _visible_dir(e)),
            key=str.lower,
        )
    except OSError:
        return {"path": str(p), "parent": None, "dirs": [], "error": "无法访问该目录", **_common_dirs()}
    parent = str(p.parent) if p.parent != p else None
    return {"path": str(p), "parent": parent, "dirs": dirs, "error": None, **_common_dirs()}
