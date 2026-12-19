"""下载任务管理：线程池队列、进度回调、取消、中断恢复。

任务快照持久化到 data/tasks.json：create 时登记，终态时移除。
服务重启时把快照里遗留的非终态任务标为"中断"写进历史——
否则用户看到的是"什么都没发生"，下载凭空消失。
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

from . import auth, config, history, logs, netcheck, sync
from .ffmpeg import locate_ffmpeg

TASKS_FILE = config.DATA_DIR / "tasks.json"
log = logs.get("tasks")


def _locate_ffmpeg() -> str | None:
    """返回可用的 ffmpeg 路径；找不到返回 None（任务会拿到明确报错）。"""
    return locate_ffmpeg()


def _friendly_error(message: str) -> str:
    """把 yt-dlp 常见英文报错翻译成用户能直接行动的中文提示。

    解析（resolver）与下载（tasks）共用：同一个错误词表，避免两处各翻各的。
    匹配前统一转小写，大小写不敏感。
    """
    low = message.lower()
    if "ffmpeg is not installed" in low:
        return "未找到 ffmpeg，无法合并音视频。请安装 ffmpeg 并加入 PATH 后重试"
    if "failed to resolve" in low or "getaddrinfo failed" in low or "name or service not known" in low:
        return "域名解析失败，请检查网络连接后重试"
    if "timed out" in low or "timeout" in low:
        return "连接超时，请检查网络或代理后重试"
    if "video is unavailable" in low or "video is not available" in low or "video unavailable" in low:
        return "视频不可用（可能已删除、私享或地区限制）"
    if "private video" in low:
        return "私享视频，需要登录有权限的账号"
    if "sign in to confirm" in low or "not a bot" in low:
        return "YouTube 要求登录验证，请先在「登录管理」导入账号，或更换网络/代理后重试"
    if "members-only" in low or "channel's members" in low or "music premium" in low:
        return "会员专属内容，需要登录有会员权限的账号"
    if "requested format" in low and "not available" in low:
        return "所选清晰度当前不可用（可能需要登录或该视频已限制），请换一档重试"
    if "http error 403" in low or "forbidden" in low:
        return (
            "访问被拒绝（403）。YouTube 常见原因：代理节点数据中心 IP 被 YouTube 风控，"
            "或解析与下载走了不同的出口（IPv6/IPv4 不一致）。请换一个代理节点（家宽节点优先）；"
            "若换节点后提示登录验证，请在「登录管理」导入 YouTube 账号后重试"
        )
    if "http error 404" in low:
        return "视频不存在（404），请检查链接"
    if "unsupported url" in low:
        return "不支持的链接，仅支持哔哩哔哩 / YouTube 视频"
    if "unable to extract" in low or "unable to download webpage" in low or "failed to fetch" in low:
        return "页面解析失败，可能是站点改版或网络受限；请升级 yt-dlp 后重试"
    if "no video formats found" in low or "no formats found" in low:
        return "未取到视频流（可能需要登录或该视频受限）"
    return message


class TaskManager:
    MAX_WORKERS = 2

    def __init__(self) -> None:
        self._tasks: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._cancels: set[str] = set()
        self._pool = ThreadPoolExecutor(max_workers=self.MAX_WORKERS, thread_name_prefix="boliu-dl")
        self.recover_interrupted()

    # ---------- 任务快照持久化 ----------

    @staticmethod
    def _load_snapshots() -> list[dict]:
        try:
            data = json.loads(TASKS_FILE.read_text("utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    @staticmethod
    def _save_snapshots(snapshots: list[dict]) -> None:
        """原子写快照（同 auth._save_index 的临时文件 + replace 方案）。"""
        config.ensure_dirs()
        tmp = TASKS_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(snapshots, ensure_ascii=False, indent=2), "utf-8")
        tmp.replace(TASKS_FILE)

    def _snapshot_upsert(self, task: dict) -> None:
        """create / 状态显著变化时刷新快照；终态由 _snapshot_remove 收尾。"""
        key_fields = ("id", "url", "selector", "quality_label", "audio_only",
                      "title", "platform", "download_dir", "created")
        with self._lock:
            task = self._tasks.get(task["id"])
            if not task:
                return
            snap = {k: task.get(k) for k in key_fields}
            snaps = [s for s in self._load_snapshots() if s.get("id") != task["id"]]
            snaps.append(snap)
            self._save_snapshots(snaps)

    def _snapshot_remove(self, task_id: str) -> None:
        snaps = [s for s in self._load_snapshots() if s.get("id") != task_id]
        self._save_snapshots(snaps)

    def recover_interrupted(self) -> int:
        """启动时把快照里的非终态任务标为"中断"写入历史，返回处理条数。

        下载目录在快照里登记过，历史按登记路径展示；不删除半成品文件
        （.part 可被 yt-dlp 续传逻辑识别，用户也可手动清理）。
        """
        count = 0
        for snap in self._load_snapshots():
            self._snapshot_remove(snap["id"])
            history.add(
                snap.get("url") or "",
                snap.get("title"),
                snap.get("platform") or "other",
                snap.get("selector"),
                snap.get("quality_label"),
                "error",
                error="任务中断：应用在下载过程中退出，请重新发起下载",
                created=snap.get("created"),
            )
            log.info("恢复中断任务 %s url=%s", snap["id"], (snap.get("url") or "")[:80])
            count += 1
        if count:
            log.info("共恢复 %d 条中断任务", count)
        return count

    def create(
        self,
        url: str,
        selector: str | None,
        quality_label: str | None,
        download_dir: str,
        audio_only: bool = False,
        audio_quality: int = 192,
    ) -> dict:
        task_id = uuid.uuid4().hex[:12]
        host = urlparse(url).hostname or ""
        platform = ("bilibili" if ("bilibili" in host or host == "b23.tv")
                    else "youtube" if ("youtube" in host or host == "youtu.be") else "other")
        task = {
            "id": task_id,
            "url": url,
            "selector": selector,
            "quality_label": quality_label,
            "audio_only": audio_only,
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
            "platform": platform,
            "download_dir": download_dir,
            "created": time.time(),
        }
        with self._lock:
            self._tasks[task_id] = task
        self._snapshot_upsert(task)
        self._pool.submit(self._run, task_id, url, selector, quality_label, download_dir,
                          audio_only, audio_quality)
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

    def _finish_cancelled(
        self,
        task_id: str,
        url: str,
        platform: str,
        selector: str | None,
        quality_label: str | None,
        filepath: Path | None = None,
        title: str | None = None,
    ) -> None:
        """按"已取消"落账：清取消标记、删除可能已产出的文件、写历史。

        取消可能发生在下载完成之后（合并 / 校准阶段）：yt-dlp 的 progress hook
        只在下载时触发，合并阶段不会再检查，所以统一在这里兜底，否则会出现
        "用户点了取消，任务最后却标完成"。
        """
        self._cancels.discard(task_id)
        if filepath is not None:
            try:
                filepath.unlink(missing_ok=True)
            except OSError:
                pass
        fields: dict = {"status": "cancelled", "error": None}
        if title:
            fields["title"] = title
        self._update(task_id, **fields)
        self._snapshot_remove(task_id)
        history.add(url, title, platform, selector, quality_label, "cancelled")

    def _run(
        self,
        task_id: str,
        url: str,
        selector: str | None,
        quality_label: str | None,
        download_dir: str,
        audio_only: bool = False,
        audio_quality: int = 192,
    ) -> None:
        host = urlparse(url).hostname or ""
        if "bilibili" in host or host == "b23.tv":
            platform = "bilibili"
        elif "youtube" in host or host == "youtu.be":
            platform = "youtube"
        else:
            platform = "other"
        # 排队阶段就点了取消：不再联网、不建目录，直接落账
        if task_id in self._cancels:
            self._finish_cancelled(task_id, url, platform, selector, quality_label)
            return
        cookies = auth.cookiefile_for_host(host)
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
            "retries": 3,
            "fragment_retries": 3,
            "concurrent_fragment_downloads": 4,
            "socket_timeout": 20,
            "progress_hooks": [hook],
        }
        if audio_only:
            # 仅音频：取最佳音轨后由 ffmpeg 转 MP3；码率限制在 64–320k
            quality = max(64, min(320, int(audio_quality)))
            opts["format"] = "bestaudio/best"
            opts["postprocessors"] = [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(quality),
            }]
        else:
            # selector 由 resolver 生成（B站 format_id / YouTube 语义表达式，均已含音轨兜底）
            opts["format"] = selector or "bestvideo*+bestaudio/best"
            opts["merge_output_format"] = "mp4"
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
                if audio_only:
                    try:
                        cand = Path(ydl.prepare_filename(info)).with_suffix(".mp3")
                    except (KeyError, TypeError):
                        cand = None
                    if cand is not None and cand.is_file():
                        filepath = cand
                if filepath is None:
                    for rd in info.get("requested_downloads") or []:
                        if rd.get("filepath"):
                            filepath = Path(rd["filepath"])
                if filepath is None:
                    filepath = Path(ydl.prepare_filename(info)).with_suffix(".mp3" if audio_only else ".mp4")
            title = info.get("title")
            # 合并 / 校准阶段 progress hook 已不再触发：下载完成后点的取消在这里生效
            if task_id in self._cancels:
                self._finish_cancelled(task_id, url, platform, selector, quality_label,
                                       filepath=filepath, title=title)
                return
            if audio_only:
                self._update(task_id, filename=str(filepath), title=title)
                result = {"offset": None, "fixed": False}  # 无视频流，音画同步不适用
            else:
                self._update(task_id, status="syncing", filename=str(filepath), title=title)
                result = sync.fix_av_offset(filepath)
            if task_id in self._cancels:
                self._finish_cancelled(task_id, url, platform, selector, quality_label,
                                       filepath=filepath, title=title)
                return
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
            history.add(url, title, platform, selector, quality_label, "done",
                        filename=str(filepath), size=size)
            self._snapshot_remove(task_id)
            log.info("下载完成 %s platform=%s size=%s file=%s",
                     task_id, platform, size, filepath.name)
        except yt_dlp.utils.YoutubeDLError as exc:
            cancelled = task_id in self._cancels
            self._cancels.discard(task_id)
            message = _friendly_error(str(exc).replace("ERROR:", "").strip())
            status = "cancelled" if cancelled else "error"
            error = None if cancelled else (message[:300] or "下载失败")
            self._update(task_id, status=status, error=error)
            with self._lock:
                task = self._tasks.get(task_id)
                title = task.get("title") if task else None
            self._snapshot_remove(task_id)
            history.add(url, title, platform, selector, quality_label, status, error=error)
            if status == "error":
                log.warning("下载失败 %s platform=%s err=%s", task_id, platform, (error or "")[:120])
            else:
                log.info("下载取消 %s platform=%s", task_id, platform)
        except Exception as exc:  # 磁盘 / 系统级异常也落到任务状态，不让线程静默死掉
            if task_id in self._cancels:
                self._finish_cancelled(task_id, url, platform, selector, quality_label)
                return
            error = f"{type(exc).__name__}: {exc}"[:300]
            self._update(task_id, status="error", error=error)
            self._snapshot_remove(task_id)
            history.add(url, None, platform, selector, quality_label, "error", error=error)
            log.warning("下载异常 %s platform=%s err=%s", task_id, platform, error[:120])
