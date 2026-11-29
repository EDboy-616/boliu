"""音画同步：ffprobe 检测 start_time 偏差，超阈值用 ffmpeg 重封装对齐（-c copy，不重编码）。"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

DIFF_THRESHOLD = 0.08  # 秒；超过则触发重封装修正


def probe_av_offset(path: Path) -> float | None:
    """视频与音频流 start_time 之差（秒）。正值表示视频比音频晚开始。"""
    proc = subprocess.run(
        [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_streams", str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
        shell=False,
    )
    streams = json.loads(proc.stdout).get("streams", [])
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
                "ffmpeg", "-y", "-v", "error",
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
