"""入口：启动本地服务并自动打开浏览器。

端口被占用时不再直接崩：先探健康检查，占用者是 boliu 就复用（打开浏览器），
是别的程序则给中文提示后退出。用户双击 start.bat 两次不会看到一堆 traceback。
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import webbrowser

import requests
import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse

from . import config, logs
from .api import router

log = logs.setup()
app = FastAPI(title="boliu 捕流", docs_url=None, redoc_url=None)
app.include_router(router)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(config.WEB_DIR / "index.html")


def _url() -> str:
    return f"http://{config.HOST}:{config.PORT}/"


def _port_in_use() -> bool:
    """端口是否已被占用（只 bind 不 listen，检查完立即释放）。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((config.HOST, config.PORT))
        except OSError:
            return True
    return False


def _is_boliu_running() -> bool:
    """占用端口的服务是否就是 boliu（健康检查），是则直接复用。"""
    try:
        session = requests.Session()
        session.trust_env = False  # 本地请求不走环境代理
        resp = session.get(_url() + "api/health", timeout=2)
        return resp.ok and bool(resp.json().get("ok"))
    except (requests.RequestException, ValueError):
        return False


def _open_browser_now() -> None:
    """打开浏览器；测试 / 无头场景可用 BOLIU_NO_BROWSER=1 关掉。"""
    if os.environ.get("BOLIU_NO_BROWSER") == "1":
        return
    webbrowser.open(_url())


def _open_browser_later() -> None:
    threading.Timer(0.8, _open_browser_now).start()


def run() -> None:
    config.ensure_dirs()
    if _port_in_use():
        if _is_boliu_running():
            print("[boliu] 服务已在运行，已为你打开浏览器。")
            _open_browser_now()
            return
        raise SystemExit(
            f"[boliu] 端口 {config.PORT} 被其他程序占用，无法启动。\n"
            "请关闭占用该端口的程序后重试。"
        )
    log.info("boliu 启动：%s", _url())
    if sys.stdout is not None:
        print(f"[boliu] 服务已启动：{_url()}  （关闭本窗口即退出）")
    _open_browser_later()
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")


if __name__ == "__main__":
    run()