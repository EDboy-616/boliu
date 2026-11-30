"""全局路径与配置。"""

from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]  # 仓库根（src/boliu/config.py -> boliu/）
DATA_DIR = BASE_DIR / "data"
WEB_DIR = BASE_DIR / "web"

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
