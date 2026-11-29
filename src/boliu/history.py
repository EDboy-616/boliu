"""下载历史：JSON 持久化。

记录终态任务（完成 / 失败 / 取消）；同文件名的完成记录去重（重复下载幂等命中时只刷新时间）。
文件删除、另存为等操作只针对记录里登记过的文件路径，不接收前端传入的任意路径。
"""

from __future__ import annotations

import json
import shutil
import threading
import time
import uuid
from pathlib import Path

from . import config

_LOCK = threading.Lock()


def _history_file() -> Path:
    return config.HISTORY_FILE


def _load() -> list[dict]:
    try:
        data = json.loads(_history_file().read_text("utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save(entries: list[dict]) -> None:
    config.ensure_dirs()
    _history_file().write_text(
        json.dumps(entries, ensure_ascii=False, indent=2),
        "utf-8",
    )


def add(
    url: str,
    title: str | None,
    platform: str,
    selector: str | None,
    quality_label: str | None,
    status: str,
    filename: str | None = None,
    size: int | None = None,
    error: str | None = None,
    created: float | None = None,
) -> dict:
    """登记一条终态记录；同名完成记录去重（刷新时间与状态）。"""
    entry = {
        "id": uuid.uuid4().hex[:12],
        "url": url,
        "title": title or url,
        "platform": platform,
        "selector": selector,
        "quality_label": quality_label,
        "status": status,
        "filename": filename,
        "size": size,
        "error": error,
        "created": created,
        "finished": None,
    }
    with _LOCK:
        entries = _load()
        if status == "done" and filename:
            for old in entries:
                if old.get("filename") == filename and old.get("status") == "done":
                    old["quality_label"] = quality_label
                    entries.remove(old)
                    entry["id"] = old["id"]
                    entry["created"] = old.get("created") or entry["created"]
                    break
        entry["finished"] = entry["finished"] or time.time()
        entries.insert(0, entry)
        _save(entries)
    return entry


def entries(limit: int = 200) -> list[dict]:
    with _LOCK:
        return _load()[:limit]


def get_entry(entry_id: str) -> dict | None:
    with _LOCK:
        entries = _load()
        return next((e for e in entries if e.get("id") == entry_id), None)


def remove(entry_id: str) -> bool:
    with _LOCK:
        entries = _load()
        before = len(entries)
        entries = [e for e in entries if e.get("id") != entry_id]
        if len(entries) == before:
            return False
        _save(entries)
        return True


def clear(delete_files: bool = False) -> int:
    """清空记录；delete_files 时连同已下载文件一起删除。"""
    with _LOCK:
        entries = _load()
        if delete_files:
            for e in entries:
                if e.get("filename"):
                    try:
                        Path(e["filename"]).unlink(missing_ok=True)
                    except OSError:
                        pass
        _save([])
        return len(entries)


def delete_file(entry_id: str) -> dict:
    """删除记录对应的磁盘文件，并移除记录。"""
    with _LOCK:
        entries = _load()
        target = next((e for e in entries if e.get("id") == entry_id), None)
        if not target:
            return {"ok": False, "message": "记录不存在"}
        filename = target.get("filename")
        if filename:
            try:
                Path(filename).unlink(missing_ok=True)
            except OSError as exc:
                return {"ok": False, "message": f"文件删除失败：{exc}"}
        entries = [e for e in entries if e.get("id") != entry_id]
        _save(entries)
        return {"ok": True}


def save_as(entry_id: str, dest_dir: str) -> dict:
    """另存为：把记录文件复制到目标目录（不存在则创建），返回目标路径。"""
    with _LOCK:
        entries = _load()
        target = next((e for e in entries if e.get("id") == entry_id), None)
    if not target:
        return {"ok": False, "message": "记录不存在"}
    src = target.get("filename")
    if not src or not Path(src).exists():
        return {"ok": False, "message": "文件已被移动或删除"}
    dest = Path(dest_dir)
    try:
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest / Path(src).name)
    except (OSError, shutil.SameFileError) as exc:
        return {"ok": False, "message": f"复制失败：{exc}"}
    return {"ok": True, "path": str(dest / Path(src).name)}


def file_exists(entry_id: str) -> bool:
    with _LOCK:
        entries = _load()
        target = next((e for e in entries if e.get("id") == entry_id), None)
    return bool(target and target.get("filename") and Path(target["filename"]).exists())
