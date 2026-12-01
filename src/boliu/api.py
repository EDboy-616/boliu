"""FastAPI 路由。"""

from __future__ import annotations

import subprocess
from pathlib import Path
from urllib.parse import urlparse

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import auth, config, fsbrowse, guard, history, logs, netcheck, resolver
from .tasks import TaskManager, _friendly_error, _locate_ffmpeg

router = APIRouter(prefix="/api")
log = logs.get("api")
manager = TaskManager()


class ParseBody(BaseModel):
    url: str


class DownloadBody(BaseModel):
    url: str
    selector: str | None = None
    quality_label: str | None = None
    audio_only: bool = False
    audio_quality: int = 192


class ClearHistoryBody(BaseModel):
    delete_files: bool = False


class SaveAsBody(BaseModel):
    dest_dir: str


class ConfigBody(BaseModel):
    download_dir: str


class YtCookiesBody(BaseModel):
    text: str


def _validated_url(raw: str) -> str:
    # 先尝试从粘贴文本中提取 URL（分享文案混排场景），提取不到再按整串校验
    extracted = guard.extract_url(raw)
    target = extracted if extracted else raw
    try:
        return guard.validate_video_url(target)
    except guard.UrlNotAllowed as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/health")
def health() -> dict:
    return {"ok": True}


@router.post("/parse")
def parse(body: ParseBody) -> dict:
    url = _validated_url(body.url)
    host = urlparse(url).hostname or ""
    cookies = auth.cookiefile_for_host(host)
    try:
        result = resolver.parse(url, cookies)
        result["logged_in"] = cookies is not None
        return result
    except Exception as exc:
        message = _friendly_error(str(exc).replace("ERROR:", "").strip())
        raise HTTPException(status_code=502, detail=f"解析失败：{message[:300]}")


@router.get("/downloads")
def list_downloads() -> dict:
    return {"tasks": manager.list()}


@router.post("/downloads")
def create_download(body: DownloadBody) -> dict:
    url = _validated_url(body.url)
    task = manager.create(
        url,
        body.selector,
        body.quality_label,
        config.load_download_dir(),
        audio_only=body.audio_only,
        audio_quality=body.audio_quality,
    )
    return {"task": task}


@router.post("/downloads/{task_id}/cancel")
def cancel_download(task_id: str) -> dict:
    if not manager.cancel(task_id):
        raise HTTPException(status_code=409, detail="任务不存在或已结束")
    return {"ok": True}


@router.get("/auth/status")
def auth_status() -> dict:
    return auth.login_status()


@router.get("/auth/browsers")
def auth_browsers() -> dict:
    """本机已安装的浏览器列表（供 YouTube cookies 自动捕获选择）。"""
    return {"browsers": auth.detect_browsers()}


@router.post("/auth/youtube/capture/{browser_id}")
def yt_capture(browser_id: str) -> dict:
    """从本机浏览器自动捕获 YouTube 登录 cookie，存为新账号。"""
    try:
        account = auth.capture_browser_cookies(browser_id)
    except RuntimeError as exc:
        log.warning("浏览器捕获失败 browser=%s err=%s", browser_id, str(exc)[:100])
        raise HTTPException(status_code=502, detail=str(exc))
    log.info("浏览器捕获成功 browser=%s account=%s", browser_id, account["id"])
    return {"ok": True, "account": account}


class AccountActionBody(BaseModel):
    platform: str
    account_id: str


@router.post("/auth/account/activate")
def account_activate(body: AccountActionBody) -> dict:
    if body.platform not in ("bilibili", "youtube"):
        raise HTTPException(status_code=400, detail="未知平台")
    if not auth.activate_account(body.platform, body.account_id):
        raise HTTPException(status_code=404, detail="账号不存在")
    log.info("切换账号 platform=%s account=%s", body.platform, body.account_id)
    return {"ok": True}


@router.post("/auth/account/delete")
def account_delete(body: AccountActionBody) -> dict:
    if body.platform not in ("bilibili", "youtube"):
        raise HTTPException(status_code=400, detail="未知平台")
    if not auth.delete_account(body.platform, body.account_id):
        raise HTTPException(status_code=404, detail="账号不存在")
    log.info("删除账号 platform=%s account=%s", body.platform, body.account_id)
    return {"ok": True}


@router.get("/net/status")
def net_status() -> dict:
    """系统代理 + 两站连通性（前端顶栏徽标展示，无用户配置项）。"""
    proxy = netcheck.system_proxy()
    return {
        "proxy": {"enabled": bool(proxy), "server": proxy},
        "youtube": netcheck.check_youtube(proxy),
        "bilibili": netcheck.check_bilibili(),
        "ffmpeg": _locate_ffmpeg() is not None,
    }


@router.get("/kernel/version")
def kernel_version() -> dict:
    """下载内核（yt-dlp）当前版本与 PyPI 最新版本对比。

    B站/YouTube 改版后旧版 yt-dlp 会解析失败，前端据此提示升级。
    查询失败不打断使用，latest 为 None 时前端不显示升级入口。
    """
    import re

    import yt_dlp

    def _tuple(v: str) -> tuple[int, ...]:
        return tuple(int(x) for x in re.findall(r"\d+", v))

    current = yt_dlp.version.__version__
    latest = None
    try:
        resp = requests.get(
            "https://pypi.org/pypi/yt-dlp/json", timeout=6, allow_redirects=False
        )
        latest = resp.json()["info"]["version"]
    except (requests.RequestException, ValueError, KeyError):
        pass
    outdated = bool(latest and _tuple(latest) > _tuple(current))
    if outdated:
        log.info("检测到 yt-dlp 有更新：current=%s latest=%s", current, latest)
    return {"current": current, "latest": latest, "outdated": outdated}


@router.post("/auth/bilibili/qrcode")
def bili_qrcode() -> dict:
    try:
        return auth.create_bili_qrcode()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"网络错误：{exc}")
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/auth/bilibili/poll")
def bili_poll(key: str) -> dict:
    try:
        return auth.poll_bili_qrcode(key)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"网络错误：{exc}")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/auth/youtube/cookies")
def yt_cookies(body: YtCookiesBody) -> dict:
    try:
        account = auth.import_youtube_cookies(body.text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "account": account}


@router.post("/auth/bilibili/logout")
def bili_logout() -> dict:
    """退出当前 active 的 B 站账号（删除其 cookies）。"""
    removed = False
    for acc in auth.list_accounts("bilibili"):
        if acc["active"]:
            removed = auth.delete_account("bilibili", acc["id"])
    return {"ok": True, "removed": removed}


@router.post("/auth/youtube/logout")
def yt_logout() -> dict:
    """退出当前 active 的 YouTube 账号（删除其 cookies）。"""
    removed = False
    for acc in auth.list_accounts("youtube"):
        if acc["active"]:
            removed = auth.delete_account("youtube", acc["id"])
    return {"ok": True, "removed": removed}


@router.get("/config")
def get_config() -> dict:
    return {"download_dir": config.load_download_dir()}


@router.get("/fs/list")
def fs_list(path: str = "") -> dict:
    """目录浏览：空路径返回盘符与常用目录，否则列出子目录。"""
    return fsbrowse.list_dirs(path)


# ---------- 下载历史 ----------

@router.get("/history")
def get_history() -> dict:
    return {"entries": history.entries()}


@router.delete("/history/{entry_id}")
def remove_history(entry_id: str) -> dict:
    if not history.remove(entry_id):
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True}


@router.post("/history/clear")
def clear_history(body: ClearHistoryBody) -> dict:
    count = history.clear(delete_files=body.delete_files)
    return {"ok": True, "removed": count}


@router.post("/history/{entry_id}/delete-file")
def delete_history_file(entry_id: str) -> dict:
    result = history.delete_file(entry_id)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return {"ok": True}


@router.post("/history/{entry_id}/save-as")
def save_as(entry_id: str, body: SaveAsBody) -> dict:
    result = history.save_as(entry_id, body.dest_dir)
    if not result["ok"]:
        raise HTTPException(status_code=400, detail=result["message"])
    return result


@router.post("/history/{entry_id}/reveal")
def reveal_history_file(entry_id: str) -> dict:
    entry = history.get_entry(entry_id)
    filename = entry.get("filename") if entry else None
    if not filename or not Path(filename).exists():
        raise HTTPException(status_code=404, detail="文件已被移动或删除")
    subprocess.run(
        ["explorer", "/select,", filename],
        capture_output=True,
        check=False,
        shell=False,
    )
    return {"ok": True}


@router.post("/config")
def set_config(body: ConfigBody) -> dict:
    path = Path(body.download_dir)
    if not path.is_absolute():
        raise HTTPException(status_code=400, detail="必须是绝对路径")
    config.save_download_dir(body.download_dir)
    return {"ok": True}
