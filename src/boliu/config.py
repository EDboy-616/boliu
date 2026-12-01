"""全局路径与配置。"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _app_dir() -> Path:
    """可写根目录：打包后是 exe 所在目录，开发时是仓库根。

    PyInstaller 会把源码解到临时 _internal/，数据目录不能跟着走，
    否则用户每次退出都会丢 cookies / 历史；便携版的 data/ 固定放 exe 同级。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def _resource_dir() -> Path:
    """只读资源根目录：打包后取 sys._MEIPASS（onedir 的 _internal/），开发时取仓库根。"""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return _app_dir()


BASE_DIR = _app_dir()
RESOURCE_DIR = _resource_dir()
DATA_DIR = BASE_DIR / "data"
WEB_DIR = RESOURCE_DIR / "web"

# 旧版单账号 cookies 文件路径，仅作迁移源使用（见 auth._migrate_legacy）
BILI_COOKIES = DATA_DIR / "bilibili.cookies.txt"
YT_COOKIES = DATA_DIR / "youtube.cookies.txt"
CONFIG_FILE = DATA_DIR / "config.json"
HISTORY_FILE = DATA_DIR / "history.json"

DOWNLOAD_DIR_DEFAULT = Path.home() / "Downloads" / "boliu"

HOST = "127.0.0.1"
PORT = 8765


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_download_dir() -> str:
    try:
        cfg = json.loads(CONFIG_FILE.read_text("utf-8"))
        return cfg.get("download_dir") or str(DOWNLOAD_DIR_DEFAULT)
    except (OSError, ValueError):
        return str(DOWNLOAD_DIR_DEFAULT)


def save_download_dir(path: str) -> None:
    ensure_dirs()
    CONFIG_FILE.write_text(
        json.dumps({"download_dir": path}, ensure_ascii=False, indent=2),
        "utf-8",
    )
