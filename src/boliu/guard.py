"""URL 白名单校验：仅 http(s)，仅两站域名，拒绝 IP 字面量（防 SSRF）。

出站 API 请求（passport.bilibili.com）额外做解析后 IP 边界校验，
阻断私网 / 环回 / 保留地址；校验与请求紧邻执行，未做 IP 固定（DNS rebinding 窗口极小）。
"""

from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

ALLOWED_HOSTS = {
    "bilibili.com",
    "www.bilibili.com",
    "m.bilibili.com",
    "b23.tv",
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


class UrlNotAllowed(ValueError):
    """URL 不在允许范围内。"""


# 后端自身发起的 API 请求，域名固定为 B 站 passport
API_HOSTS = {"passport.bilibili.com"}


def validate_outbound_url(url: str) -> str:
    """出站 API 请求前校验：仅 https、域名白名单、解析后 IP 必须全部为公网。"""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise UrlNotAllowed("出站请求仅允许 https")
    host = (parsed.hostname or "").lower().rstrip(".")
    if host not in API_HOSTS:
        raise UrlNotAllowed("出站域名不在白名单")
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UrlNotAllowed(f"域名解析失败：{host}") from exc
    for info in infos:
        addr = ipaddress.ip_address(info[4][0].split("%")[0])
        if not addr.is_global:
            raise UrlNotAllowed(f"域名解析到非公网地址：{host}")
    return url


def extract_url(raw: str | None) -> str | None:
    """从任意粘贴文本中提取第一个候选视频 URL。

    用户常直接粘贴分享文本，如：
      【消费增长的真相】https://www.bilibili.com/video/BV...?vd_source=xxx
      看看这个 https://youtu.be/xxx 分享给你
    策略：按空白与常见包裹符切分 → 找含合法 scheme 的片段 → 校验域名白名单。
    找不到返回 None（调用方走原有整串校验给出明确错误）。
    """
    if not raw:
        return None
    text = raw.strip()
    if not text or len(text) > 8192:
        return None
    # 【】"" '' 「」等分享文案常用包裹符也按边界切开
    parts = re.split(r"[\s　【】「」『』\"'“”‘’<>()\\|]+", text)
    for part in parts:
        if "://" not in part:
            continue
        cand = part.rstrip(".,;:!?、，。！？）】》")
        if not cand or len(cand) > 2048:
            continue
        try:
            validate_video_url(cand)
            return cand
        except UrlNotAllowed:
            continue
    return None


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def validate_video_url(raw: str | None) -> str:
    if not raw:
        raise UrlNotAllowed("URL 为空")
    raw = raw.strip()
    if not raw or len(raw) > 2048:
        raise UrlNotAllowed("URL 为空或超长")
    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        raise UrlNotAllowed("仅允许 http/https")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host or _is_ip_literal(host):
        raise UrlNotAllowed("禁止直接使用 IP 地址")
    if host not in ALLOWED_HOSTS and not any(host.endswith("." + d) for d in ALLOWED_HOSTS):
        raise UrlNotAllowed("仅支持哔哩哔哩与 YouTube 的视频链接")
    return raw
