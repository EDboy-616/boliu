"""下载任务管理：线程池队列、进度回调、取消。"""

from __future__ import annotations

import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from . import auth, history, netcheck, sync

# ffmpeg 可执行文件名 → 备选查找路径（PATH 找不到时依次探测）。
# FormatFactory 等软件自带完整 ffmpeg，装了它的机器没有独立安装也能用。
_FFMPEG_FALLBACKS = [
    Path("C:/APP/FormatFactory/ffmpeg.exe"),
    Path("C:/ffmpeg/bin/ffmpeg.exe"),
    Path.home() / "scoop/shims/ffmpeg.exe",
    Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe",
]


def _locate_ffmpeg() -> str | None:
    """返回可用的 ffmpeg 路径；找不到返回 None（任务会拿到明确报错）。"""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for cand in _FFMPEG_FALLBACKS:
        try:
            if cand.is_file():
                return str(cand)
        except OSError:
            continue
    return None


def _friendly_error(message: str) -> str:
    """把 yt-dlp 常见英文报错翻译成用户能直接行动的中文提示。"""
    if "ffmpeg is not installed" in message:
        return "未找到 ffmpeg，无法合并音视频。请安装 ffmpeg 并加入 PATH 后重试"
    if "Failed to resolve" in message or "getaddrinfo failed" in message:
        return "域名解析失败，请检查网络连接后重试"
    if "not available" in message and "requested format" in message.lower():
        return "所选清晰度当前不可用（可能需要登录或该视频已限制），请换一档重试"
    return message


class TaskManager:
    MAX_WORKERS = 2

    def __init__(self) -> None:
        self._tasks: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._cancels: set[str] = set()
        self._pool = ThreadPoolExecutor(max_workers=self.MAX_WORKERS, thread_name_prefix="boliu-dl")

    def create(self, url: str, selector: str | None, quality_label: str | None, download_dir: str) -> dict:
        task_id = uuid.uuid4().hex[:12]
        task = {
            "id": task_id,
            "url": url,
            "selector": selector,
            "quality_label": quality_label,
            "status": "queued",
            "title": None,
            "filename": None,
            "percent": 0.0,
            "downloaded": 0,
            "total": 0,
            "speed": 0.0,
            "eta": None,
            "error": None,
            "av_offset": None,
            "av_fixed": False,
            "created": time.time(),
        }
        with self._lock:
            self._tasks[task_id] = task
        self._pool.submit(self._run, task_id, url, selector, quality_label, download_dir)
        return dict(task)

    def list(self) -> list[dict]:
        with self._lock:
            tasks = [dict(t) for t in self._tasks.values()]
        return sorted(tasks, key=lambda t: t["created"], reverse=True)

    def cancel(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if not task or task["status"] in ("done", "error", "cancelled"):
                return False
            self._cancels.add(task_id)
            if task["status"] == "queued":
                task["status"] = "cancelled"
            return True

    def _update(self, task_id: str, **fields) -> None:
        with self._lock:
            task = self._tasks.get(task_id)
            if task:
                task.update(fields)

    def _run(self, task_id: str, url: str, selector: str | None, quality_label: str | None, download_dir: str) -> None:
        host = urlparse(url).hostname or ""
        cookies = auth.cookiefile_for_host(host)
        if "bilibili" in host or host == "b23.tv":
            platform = "bilibili"
        elif "youtube" in host or host == "youtu.be":
            platform = "youtube"
        else:
            platform = "other"
        Path(download_dir).mkdir(parents=True, exist_ok=True)

        def hook(d: dict) -> None:
            if task_id in self._cancels:
                raise yt_dlp.utils.DownloadCancelled("用户取消")
            if d.get("status") == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                done = d.get("downloaded_bytes") or 0
                self._update(
                    task_id,
                    status="downloading",
                    downloaded=done,
                    total=total,
                    speed=d.get("speed") or 0.0,
                    eta=d.get("eta"),
                    percent=(done / total * 100.0) if total else 0.0,
                )
            elif d.get("status") == "finished":
                self._update(task_id, status="merging", percent=100.0)

        opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "outtmpl": str(Path(download_dir) / "%(title).150B [%(id)s].%(ext)s"),
            # selector 由 resolver 生成（B站 format_id / YouTube 语义表达式，均已含音轨兜底）
            "format": selector or "bestvideo*+bestaudio/best",
            "merge_output_format": "mp4",
            "retries": 3,
            "fragment_retries": 3,
            "concurrent_fragment_downloads": 4,
            "socket_timeout": 20,
            "progress_hooks": [hook],
        }
        if cookies:
            opts["cookiefile"] = str(cookies)
        proxy = netcheck.system_proxy()
        if proxy:
            opts["proxy"] = proxy
        ffmpeg = _locate_ffmpeg()
        if ffmpeg:
            opts["ffmpeg_location"] = ffmpeg

        try:
            self._update(task_id, status="downloading")
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                info = yt_dlp.YoutubeDL.sanitize_info(info)
                filepath = None
                for rd in info.get("requested_downloads") or []:
                    if rd.get("filepath"):
                        filepath = Path(rd["filepath"])
                if filepath is None:
                    filepath = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
            self._update(task_id, status="syncing", filename=str(filepath), title=info.get("title"))
            result = sync.fix_av_offset(filepath)
            try:
                size = filepath.stat().st_size
            except OSError:
                size = None
            self._update(
                task_id,
                status="done",
                percent=100.0,
                av_offset=result.get("offset"),
                av_fixed=result.get("fixed"),
                filename=str(filepath),
            )
            history.add(url, info.get("title"), platform, selector, quality_label, "done",
                        filename=str(filepath), size=size)
        except yt_dlp.utils.YoutubeDLError as exc:
            cancelled = task_id in self._cancels
            self._cancels.discard(task_id)
            message = _friendly_error(str(exc).replace("ERROR:", "").strip())
            status = "cancelled" if cancelled else "error"
            self._update(task_id, status=status,
                         error=message[:300] or ("已取消" if cancelled else "下载失败"))
            with self._lock:
                task = self._tasks.get(task_id)
                title = task.get("title") if task else None
            history.add(url, title, platform, selector, quality_label, status, error=message[:300] or None)
        except Exception as exc:  # 磁盘 / 系统级异常也落到任务状态，不让线程静默死掉
            self._update(task_id, status="error", error=f"{type(exc).__name__}: {exc}"[:300])
            history.add(url, None, platform, selector, quality_label, "error",
                        error=f"{type(exc).__name__}: {exc}"[:300])
