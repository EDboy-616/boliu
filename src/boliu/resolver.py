"""yt-dlp 解析：URL → 标题 / 封面 / 清晰度档位列表。

档位规则：视频流（含音画合一）按 (清晰度名, 编码) 去重取码率最高者；
B 站用官方 format_note 命名（1080P 高码率 / 杜比视界等），YouTube 用高度合成。

selector：下载时用的格式表达式。YouTube 的 format_id 跨请求不稳定
（解析与下载是两次独立解析，格式集可能不同），必须用 height/fps 语义化
选择器并带 fallback；B 站 quality id 固定，直接用 format_id。
"""

from __future__ import annotations

from pathlib import Path

import yt_dlp

from . import netcheck

_CODEC_LABELS = (
    ("avc1", "H.264"),
    ("h264", "H.264"),
    ("hev1", "H.265"),
    ("hvc1", "H.265"),
    ("av01", "AV1"),
    ("vp9", "VP9"),
    ("vp09", "VP9"),
)


def _codec_label(vcodec: str) -> str:
    v = (vcodec or "").split(".")[0]
    for prefix, label in _CODEC_LABELS:
        if v.startswith(prefix):
            return label
    return ""


def parse(url: str, cookies_path: Path | None) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
        "socket_timeout": 20,
    }
    proxy = netcheck.system_proxy()
    if proxy:
        opts["proxy"] = proxy
    if cookies_path:
        opts["cookiefile"] = str(cookies_path)
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    info = yt_dlp.YoutubeDL.sanitize_info(info)
    return {
        "title": info.get("title"),
        "uploader": info.get("uploader") or info.get("channel"),
        "duration": info.get("duration"),
        "thumbnail": info.get("thumbnail"),
        "webpage_url": info.get("webpage_url") or url,
        "extractor": (info.get("extractor_key") or "").lower(),
        "qualities": _qualities(info),
    }


def _qualities(info: dict) -> list[dict]:
    is_bili = "bilibili" in (info.get("extractor_key") or "").lower()
    duration = float(info.get("duration") or 0)
    # 最大音轨码率（kbps），用于估算"视频+音频"总下载体积
    audio_tbr = 0.0
    for f in info.get("formats") or []:
        if f.get("vcodec") in (None, "none"):
            audio_tbr = max(audio_tbr, float(f.get("tbr") or f.get("abr") or 0))
    best: dict[tuple, dict] = {}
    for f in info.get("formats") or []:
        if f.get("vcodec") in (None, "none"):
            continue
        height = int(f.get("height") or 0)
        fps = int(f.get("fps") or 0)
        codec = _codec_label(f.get("vcodec") or "")
        size = int(f.get("filesize") or f.get("filesize_approx") or 0)
        tbr = float(f.get("tbr") or 0)
        # 预估下载体积：视频流（精确或按码率折算）+ 音轨（按码率折算）
        v_size = size
        if not v_size and duration and tbr:
            v_size = int(tbr * 1000 / 8 * duration)
        est = 0
        if duration:
            est = v_size + int(audio_tbr * 1000 / 8 * duration)
        elif v_size:
            est = v_size
        if is_bili:
            note = (f.get("format_note") or "").strip()
            label = note or (f"{height}p" if height else str(f.get("format_id") or "?"))
            if fps and fps not in (25, 30) and str(fps) not in label:
                label = f"{label} {fps}帧"
            key = (label, codec)
            # B 站 quality id 固定，直接 format_id；+bestaudio 兜底音轨
            selector = f"{f.get('format_id')}+bestaudio/{f.get('format_id')}"
        else:
            label = f"{height}p" + (f"{fps}帧" if fps and fps > 30 else "")
            key = (height, fps)
            # YouTube format_id 跨请求不稳定，用 height/fps 语义选择 + 三级 fallback
            h = height or 10000
            fps_guard = f"[fps<={fps}]" if fps else ""
            selector = (
                f"bestvideo[height={height}]{fps_guard}+bestaudio"
                f"/bestvideo[height<={h}]+bestaudio"
                f"/best[height<={h}]"
                if height
                else "bestvideo*+bestaudio/best"
            )
        cand = {
            "format_id": str(f.get("format_id")),
            "selector": selector,
            "label": label,
            "codec": codec,
            "height": height,
            "fps": fps,
            "size": size,
            "est_size": est or None,
            "tbr": tbr,
        }
        prev = best.get(key)
        if prev is None or (tbr, size) > (prev["tbr"], prev["size"]):
            best[key] = cand
    items = list(best.values())
    # 同名档位存在多种编码时才追加编码后缀（B 站单编码场景保持官方命名干净）
    count_by_label: dict[str, int] = {}
    for q in items:
        count_by_label[q["label"]] = count_by_label.get(q["label"], 0) + 1
    out = []
    for q in items:
        label = q["label"]
        if count_by_label[label] > 1 and q["codec"]:
            label = f"{label} / {q['codec']}"
        out.append({**q, "label": label})
    return sorted(out, key=lambda q: (q["height"], q["fps"], q["tbr"]), reverse=True)
