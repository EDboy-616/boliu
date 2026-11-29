"""网络探测：读系统代理（Windows 注册表），检测 YouTube / B 站连通性。

策略：检测到系统代理即应用于 yt-dlp（YouTube 必需，无用户配置项）；
B 站 passport 请求显式禁代理直连（国内直连最优）。
连不通就如实显示不通。
"""

from __future__ import annotations

import time

import requests

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
}
_TIMEOUT = 6


def parse_proxy_server(raw: str | None) -> str | None:
    """解析注册表 ProxyServer 值 → http://host:port；无有效值返回 None。"""
    if not raw:
        return None
    raw = raw.strip()
    if not raw or raw == "<local>":
        return None
    if "=" in raw:
        # 分协议格式：http=...;https=...;ftp=...，优先 https
        chosen = ""
        for part in raw.split(";"):
            if "=" not in part:
                continue
            scheme, _, val = part.partition("=")
            scheme = scheme.strip().lower()
            val = val.strip()
            if not val:
                continue
            if scheme == "https":
                chosen = val
                break
            if scheme == "http" and not chosen:
                chosen = val
        raw = chosen
        if not raw:
            return None
    if "://" not in raw:
        raw = "http://" + raw
    return raw


def system_proxy() -> str | None:
    """读 Windows 系统代理（IE 设置）。未启用 / 非 Windows / 读失败返回 None。"""
    try:
        import winreg
    except ImportError:
        return None
    try:
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        )
    except OSError:
        return None
    with key:
        try:
            enabled = winreg.QueryValueEx(key, "ProxyEnable")[0]
        except OSError:
            return None
        if not enabled:
            return None
        try:
            server = winreg.QueryValueEx(key, "ProxyServer")[0]
        except OSError:
            return None
        return parse_proxy_server(server)


def check_youtube(proxy: str | None) -> dict:
    """YouTube 连通性：generate_204 探测端点，204 即通。"""
    proxies = {"http": proxy, "https": proxy} if proxy else None
    start = time.perf_counter()
    try:
        resp = requests.get(
            "https://www.youtube.com/generate_204",
            headers=_HEADERS,
            timeout=_TIMEOUT,
            allow_redirects=False,
            proxies=proxies,
        )
        ok = resp.status_code == 204
        error = None if ok else f"HTTP {resp.status_code}"
    except requests.RequestException as exc:
        ok = False
        error = f"{type(exc).__name__}: {exc}"[:120]
    latency = int((time.perf_counter() - start) * 1000)
    return {
        "ok": ok,
        "via": "proxy" if proxy else "direct",
        "latency_ms": latency if ok else None,
        "error": error,
    }


def check_bilibili() -> dict:
    """B 站连通性：首页 HEAD 请求，2xx/3xx 即通。"""
    start = time.perf_counter()
    try:
        resp = requests.head(
            "https://www.bilibili.com/",
            headers=_HEADERS,
            timeout=_TIMEOUT,
            allow_redirects=False,
        )
        ok = 200 <= resp.status_code < 400
        error = None if ok else f"HTTP {resp.status_code}"
    except requests.RequestException as exc:
        ok = False
        error = f"{type(exc).__name__}: {exc}"[:120]
    latency = int((time.perf_counter() - start) * 1000)
    return {"ok": ok, "via": "direct", "latency_ms": latency if ok else None, "error": error}
