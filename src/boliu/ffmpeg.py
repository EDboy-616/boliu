"""ffmpeg / ffprobe 探测：PATH → 常见安装位置 → imageio-ffmpeg 内置二进制。

imageio-ffmpeg（PyPI 依赖）自带各平台 ffmpeg 可执行文件，用户无需自己安装；
系统 PATH 里已有的 ffmpeg 优先，尊重用户自己的版本。imageio-ffmpeg 不含
ffprobe，缺失时 sync 会降级用 `ffmpeg -i` 解析流信息。
"""

from __future__ import annotations

import shutil
from pathlib import Path

# PATH 找不到时的常见安装位置（FormatFactory 等软件自带完整 ffmpeg）
_FALLBACKS = [
    Path("C:/APP/FormatFactory/ffmpeg.exe"),
    Path("C:/ffmpeg/bin/ffmpeg.exe"),
    Path.home() / "scoop/shims/ffmpeg.exe",
    Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe",
]


def locate_ffmpeg() -> str | None:
    """返回可用的 ffmpeg 路径；都找不到返回 None（任务会给明确中文报错）。"""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in _FALLBACKS:
        try:
            if cand.is_file():
                return str(cand)
        except OSError:
            continue
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None
    return exe or None


def locate_ffprobe() -> str | None:
    """返回可用的 ffprobe 路径；没有独立 ffprobe 时返回 None（调用方降级）。"""
    found = shutil.which("ffprobe")
    if found:
        return found
    for cand in _FALLBACKS:
        try:
            sibling = cand.with_name("ffprobe.exe")
            if sibling.is_file():
                return str(sibling)
        except OSError:
            continue
    return None