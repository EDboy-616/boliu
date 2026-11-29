"""入口：启动本地服务并自动打开浏览器。"""

from __future__ import annotations

import threading
import webbrowser

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse

from . import config
from .api import router

app = FastAPI(title="boliu 捕流", docs_url=None, redoc_url=None)
app.include_router(router)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(config.WEB_DIR / "index.html")


def run() -> None:
    config.ensure_dirs()
    url = f"http://{config.HOST}:{config.PORT}/"
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=config.HOST, port=config.PORT, log_level="warning")


if __name__ == "__main__":
    run()
