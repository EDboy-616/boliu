"""登录态管理：B 站扫码登录、YouTube cookies.txt 导入。

B 站走 passport 公开二维码接口（与网页端扫码登录同源），
成功后把会话 cookie 落地为 Netscape 格式 cookies.txt 保存，供 yt-dlp 使用。
YouTube 不支持程序化登录，由用户从浏览器扩展导出 cookies.txt 导入。
"""

from __future__ import annotations

import io
import ipaddress
import socket
from http.cookiejar import MozillaCookieJar
from pathlib import Path

import qrcode
import qrcode.image.svg
import requests

from . import config

_TIMEOUT = 15

# B 站风控：无浏览器 UA 的请求返回 412
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com/",
}

_POLL_STATUS = {86101: "waiting", 86090: "scanned", 86038: "expired"}


def _bili_ok() -> bool:
    return _jar_has(config.BILI_COOKIES, require="SESSDATA")


def _yt_ok() -> bool:
    return _jar_has(config.YT_COOKIES)


def _jar_has(path: Path, require: str | None = None) -> bool:
    if not path.exists():
        return False
    try:
        jar = MozillaCookieJar(str(path))
        jar.load(ignore_discard=True, ignore_expires=True)
        if require:
            return any(c.name == require for c in jar)
        return len(jar) > 0
    except (OSError, ValueError):
        return False


def login_status() -> dict:
    return {"bilibili": _bili_ok(), "youtube": _yt_ok()}


def logout_bili() -> bool:
    existed = config.BILI_COOKIES.exists()
    config.BILI_COOKIES.unlink(missing_ok=True)
    return existed


def logout_yt() -> bool:
    existed = config.YT_COOKIES.exists()
    config.YT_COOKIES.unlink(missing_ok=True)
    return existed


def cookiefile_for_host(host: str) -> Path | None:
    """按域名挑 cookies 文件；未登录时返回 None（yt-dlp 匿名解析）。"""
    host = (host or "").lower()
    if host == "b23.tv" or "bilibili" in host:
        return config.BILI_COOKIES if _bili_ok() else None
    if host == "youtu.be" or "youtube" in host:
        return config.YT_COOKIES if _yt_ok() else None
    return None


def _check_dns_public(host: str) -> None:
    """出站域名校验：仅允许 passport.bilibili.com，且解析 IP 必须全部为公网。"""
    if host != "passport.bilibili.com":
        raise RuntimeError("出站域名不在白名单")
    addrs = {info[4][0].split("%")[0] for info in socket.getaddrinfo(host, None)}
    for addr_str in addrs:
        addr = ipaddress.ip_address(addr_str)
        if not addr.is_global:
            raise RuntimeError(f"域名解析到非公网地址：{host}")


def create_bili_qrcode() -> dict:
    """生成 B 站登录二维码，返回 qrcode_key 与内嵌 SVG（前端直接渲染）。"""
    _check_dns_public("passport.bilibili.com")
    resp = requests.get(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/generate",
        headers=_HEADERS,
        timeout=15,
        allow_redirects=False,
        proxies={"http": None, "https": None},  # B 站国内直连，禁用环境代理
    )
    payload = resp.json()
    if payload.get("code") != 0:
        raise RuntimeError(f"B 站二维码接口异常：{payload.get('message')}")
    data = payload["data"]
    qr = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(data["url"])
    qr.make()
    buf = io.BytesIO()
    qr.make_image(image_factory=qrcode.image.svg.SvgPathImage).save(buf)
    return {"qrcode_key": data["qrcode_key"], "svg": buf.getvalue().decode("utf-8")}


def poll_bili_qrcode(qrcode_key: str) -> dict:
    """轮询扫码状态；确认成功时把会话 cookie 写入 cookies.txt。"""
    _check_dns_public("passport.bilibili.com")
    resp = requests.get(
        "https://passport.bilibili.com/x/passport-login/web/qrcode/poll",
        params={"qrcode_key": qrcode_key},
        headers=_HEADERS,
        timeout=15,
        allow_redirects=False,
        proxies={"http": None, "https": None},  # B 站国内直连，禁用环境代理
    )
    payload = resp.json()
    code = (payload.get("data") or {}).get("code")
    if code == 0:
        _save_cookies(resp.cookies)
        return {"status": "confirmed"}
    return {"status": _POLL_STATUS.get(code, "waiting"), "message": payload.get("message")}


def _save_cookies(jar) -> None:
    config.ensure_dirs()
    out = MozillaCookieJar(str(config.BILI_COOKIES))
    for cookie in jar:
        out.set_cookie(cookie)
    out.save(str(config.BILI_COOKIES), ignore_discard=True, ignore_expires=True)


def import_youtube_cookies(text: str) -> int:
    """导入 Netscape 格式的 YouTube cookies 文本，返回导入条数。"""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("内容为空")
    lines = [ln for ln in cleaned.splitlines() if ln.strip() and not ln.startswith("#")]
    yt_lines = [ln for ln in lines if "\t" in ln and ln.split("\t")[0].rstrip(".").endswith("youtube.com")]
    if not yt_lines:
        raise ValueError("未找到 youtube.com 的 cookie 条目（请用 Netscape 格式导出）")
    config.ensure_dirs()
    body = ""
    if not cleaned.startswith("# Netscape"):
        body += "# Netscape HTTP Cookie File\n"
    body += "\n".join(yt_lines) + "\n"
    config.YT_COOKIES.write_text(body, "utf-8")
    return len(yt_lines)
