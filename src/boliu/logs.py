"""结构化日志：滚动文件落到 data/logs/，控制台只出关键行。

本地单用户工具，日志的价值是"事后排查用户反馈"：
- 下载任务终态（done/error/cancelled/interrupted）必留一行，含平台与错误摘要
- 登录态变更、启动恢复也记录
- 文件按天滚动，保留 7 天，避免无限膨胀
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

from . import config

LOG_DIR = config.DATA_DIR / "logs"
_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"
_DATEFMT = "%Y-%m-%d %H:%M:%S"

_configured = False


def setup() -> logging.Logger:
    """初始化根 logger（幂等）：滚动文件 + 简洁控制台。"""
    global _configured
    root = logging.getLogger("boliu")
    if _configured:
        return root
    _configured = True
    root.setLevel(logging.INFO)
    formatter = logging.Formatter(_FORMAT, datefmt=_DATEFMT)

    try:
        config.ensure_dirs()
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.TimedRotatingFileHandler(
            LOG_DIR / "boliu.log", when="midnight", backupCount=7, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError:
        pass  # data/ 不可写时退化为仅控制台，不影响功能

    # 无控制台的打包模式（pythonw / --noconsole）下 sys.stderr 为 None，跳过控制台 handler
    if sys.stderr is not None:
        console = logging.StreamHandler()
        console.setFormatter(logging.Formatter("%(levelname)s [%(name)s] %(message)s"))
        console.setLevel(logging.WARNING)  # 控制台只出警告及以上，避免刷屏
        root.addHandler(console)
    root.propagate = False
    return root


def get(name: str) -> logging.Logger:
    return logging.getLogger("boliu." + name)
