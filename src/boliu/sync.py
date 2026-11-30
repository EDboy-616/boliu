"""音画同步：ffprobe 检测 start_time 偏差，超阈值用 ffmpeg 重封装对齐（-c copy，不重编码）。"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

DIFF_THRESHOLD = 0.08  # 秒；超过则触发重封装修正

# 与 tasks._FFMPEG_FALLBACKS 同源：PATH 找不到时探测常见安装位置
_FFMPEG_FALLBACKS = [
    Path("C:/APP/FormatFactory/ffmpeg.exe"),
    Path("C:/ffmpeg/bin/ffmpeg.exe"),
    Path.home() / "scoop/shims/ffmpeg.exe",
    Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe",
]


def _exe(name: str) -> str:
    """返回 ffmpeg/ffprobe 的可用路径；找不到回退到 ffmpeg（ffprobe 可由 ffmpeg -i 兼职）。"""
    found = shutil.which(name)
    if found:
        return found
    for base in _FFMPEG_FALLBACKS:
        try:
            if base.is_file():
                if name == "ffprobe":
                    sibling = base.with_name("ffprobe.exe")
                    if sibling.is_file():
                        return str(sibling)
                    return str(base)  # 无独立 ffprobe：调用方用 ffmpeg -i 兼职探测
                return str(base)
        except OSError:
            continue
    return name  # 交回原名单靠报错提示


def _probe_streams(path: Path) -> list[dict]:
    """取流信息。优先 ffprobe（JSON 稳定）；缺失时降级 ffmpeg -i 解析 stderr。

    encoding 指定 utf-8：文件名含中文/特殊字符时 ffmpeg 输出按系统默认 GBK 解码会炸
    （UnicodeDecodeError → stderr=None）。
    """
    exe = _exe("ffprobe")
    if exe.endswith(("ffprobe.exe", "ffprobe")):
        proc = subprocess.run(
            [exe, "-v", "quiet", "-print_format", "json", "-show_streams", str(path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            check=False, shell=False,
        )
        if proc.returncode == 0:
            return json.loads(proc.stdout).get("streams", [])
    # 降级：ffmpeg -i 的 stderr 里解析 start_time（无 JSON，逐流 grep）
    proc = subprocess.run(
        [_exe("ffmpeg"), "-hide_banner", "-i", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        check=False, shell=False,
    )
    streams = []
    cur = None
    for line in (proc.stderr or "").splitlines():
        s = line.strip()
        if s.startswith("Stream #"):
            if cur:
                streams.append(cur)
            cur = {"codec_type": "video" if "Video:" in s else ("audio" if "Audio:" in s else None),
                   "start_time": None}
            import re as _re
            m = _re.search(r"start: ([0-9.\-]+)", s)
            if m:
                cur["start_time"] = m.group(1)
        elif cur is not None and s.startswith("Duration:"):
            continue
    if cur:
        streams.append(cur)
    return [s for s in streams if s["codec_type"]]


def probe_av_offset(path: Path) -> float | None:
    """视频与音频流 start_time 之差（秒）。正值表示视频比音频晚开始。"""
    try:
        streams = _probe_streams(path)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video or not audio:
        return None
    v_start = float(video.get("start_time") or 0)
    a_start = float(audio.get("start_time") or 0)
    return v_start - a_start


def fix_av_offset(path: Path) -> dict:
    """检测偏差；超过阈值时把视频流平移 -offset 后与原音频一起重封装。"""
    offset = probe_av_offset(path)
    if offset is None or abs(offset) <= DIFF_THRESHOLD:
        return {"offset": offset, "fixed": False}
    tmp = path.with_name(path.stem + ".sync" + path.suffix)
    try:
        subprocess.run(
            [
                _exe("ffmpeg"), "-y", "-v", "error",
                "-itsoffset", f"{-offset:.3f}", "-i", str(path),
                "-i", str(path),
                "-map", "0:v", "-map", "1:a",
                "-c", "copy",
                "-movflags", "+faststart",
                str(tmp),
            ],
            capture_output=True,
            text=True,
            check=True,
            shell=False,
        )
    except (subprocess.CalledProcessError, OSError):
        return {"offset": offset, "fixed": False}
    tmp.replace(path)
    return {"offset": offset, "fixed": True}
