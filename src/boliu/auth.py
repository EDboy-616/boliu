"""登录态管理：多账号存储、B 站扫码登录、YouTube cookies 导入（浏览器自动捕获 / 手动粘贴）。

账号模型：每个账号一个 Netscape cookies 文件 + accounts.json 索引（含 active 标记）。
cookiefile_for_host 只返回 active 账号的文件；切换账号即改 active，无需动 yt-dlp 侧。

B 站走 passport 公开二维码接口（与网页端扫码登录同源），成功后经 nav API 取昵称命名账号；
YouTube 不支持程序化登录，优先从本机浏览器直接捕获 cookie（yt-dlp 能力），手动粘贴作兜底。
"""

from __future__ import annotations

import io
import ipaddress
import json
import logging
import socket
import threading
import time
import uuid
from http.cookiejar import MozillaCookieJar
from pathlib import Path

import qrcode
import qrcode.image.svg
import requests

from . import config

ACCOUNTS_FILE = config.DATA_DIR / "accounts.json"
ACCOUNTS_DIR = config.DATA_DIR / "accounts"

_TIMEOUT = 15

# B 站风控：无浏览器 UA 的请求返回 412
_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Referer": "https://www.bilibili.com/",
}

_POLL_STATUS = {86101: "waiting", 86090: "scanned", 86038: "expired"}

# 已确认登录的 qrcode_key：前端轮询重入（上一请求未返回又触发下一次）时防止重复建号
_CONFIRMED_KEYS: set[str] = set()
_CONFIRMED_LOCK = threading.Lock()

# 平台 → 登录特征 cookie（存在任一即视为有效登录态）。
# 浏览器即使未登录 YouTube 也有 PREF 等匿名 cookie，不能用"有 cookie"判断登录。
_LOGIN_COOKIES = {
    "bilibili": ("SESSDATA",),
    "youtube": ("SID", "SAPISID", "__Secure-1PSID", "__Secure-3PSID"),
}

# ---------- 账号索引 ----------

# 读-改-写全程持锁：扫码确认 / 浏览器捕获 / 切换删除可能并发发生
_IDX_LOCK = threading.Lock()

_MIGRATED = False


def _migrate_legacy() -> None:
    """旧版单账号 cookies 文件（data/*.cookies.txt）一次性迁入账号体系。

    只在索引为空时执行；迁移后旧文件删除。避免升级用户静默掉登录。
    """
    global _MIGRATED
    if _MIGRATED:
        return
    _MIGRATED = True
    legacy = [
        ("bilibili", config.BILI_COOKIES, "B站账号（迁移）", ("SESSDATA",)),
        ("youtube", config.YT_COOKIES, "YouTube（迁移）", _LOGIN_COOKIES["youtube"]),
    ]
    with _IDX_LOCK:
        idx = _load_index()
        if any(_platform_list(idx, p) for p, _, _, _ in legacy):
            return  # 已有账号，不动
        for platform, path, name, login_names in legacy:
            if not path.exists():
                continue
            try:
                jar = MozillaCookieJar(str(path))
                jar.load(ignore_discard=True, ignore_expires=True)
            except (OSError, ValueError):
                continue
            if not any(c.name in login_names for c in jar):
                continue  # 匿名/无效 cookie，丢弃
            ACCOUNTS_DIR.mkdir(parents=True, exist_ok=True)
            acc_id = uuid.uuid4().hex[:10]
            out = MozillaCookieJar(str(_acc_file(platform, acc_id)))
            for cookie in jar:
                out.set_cookie(cookie)
            out.save(str(_acc_file(platform, acc_id)), ignore_discard=True, ignore_expires=True)
            _platform_list(idx, platform).append(
                {"id": acc_id, "name": name, "added": time.time(), "active": False}
            )
            path.unlink(missing_ok=True)
        # 迁移不顶掉已有 active：仅当平台还没有有效 active 时才把迁移账号设为生效
        for platform, _, _, login_names in legacy:
            entries = _platform_list(idx, platform)
            if not entries:
                continue
            current = _active_entry(idx, platform)
            if current is None or not _entry_valid(platform, current):
                latest = max(entries, key=lambda e: e.get("added") or 0)
                _set_active(idx, platform, latest["id"])
        _save_index(idx)


def _load_index() -> dict:
    try:
        data = json.loads(ACCOUNTS_FILE.read_text("utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def _save_index(idx: dict) -> None:
    """原子写：先写临时文件再 replace，避免中途崩溃留下损坏索引。"""
    config.ensure_dirs()
    tmp = ACCOUNTS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(idx, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(ACCOUNTS_FILE)


def _platform_list(idx: dict, platform: str) -> list[dict]:
    return idx.setdefault(platform, [])


def _acc_file(platform: str, acc_id: str) -> Path:
    return ACCOUNTS_DIR / f"{platform}.{acc_id}.cookies.txt"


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


def _entry_valid(platform: str, entry: dict) -> bool:
    return _jar_has_any(_acc_file(platform, entry["id"]), _LOGIN_COOKIES.get(platform, ()))


def _jar_has_any(path: Path, names: tuple[str, ...]) -> bool:
    """cookie 文件存在且包含 names 中任一登录特征 cookie。"""
    if not names:
        return _jar_has(path)
    if not path.exists():
        return False
    try:
        jar = MozillaCookieJar(str(path))
        jar.load(ignore_discard=True, ignore_expires=True)
        return any(c.name in names for c in jar)
    except (OSError, ValueError):
        return False


def _active_entry(idx: dict, platform: str) -> dict | None:
    for entry in _platform_list(idx, platform):
        if entry.get("active"):
            return entry
    return None


def list_accounts(platform: str) -> list[dict]:
    """账号列表（附 valid 标记），active 者排最前，其余按添加时间倒序。"""
    with _IDX_LOCK:
        idx = _load_index()
    items = []
    for entry in _platform_list(idx, platform):
        items.append({
            "id": entry["id"],
            "name": entry.get("name") or "账号",
            "added": entry.get("added"),
            "active": bool(entry.get("active")),
            "valid": _entry_valid(platform, entry),
        })
    items.sort(key=lambda e: (not e["active"], -(e.get("added") or 0)))
    return items


def _set_active(idx: dict, platform: str, acc_id: str) -> None:
    for entry in _platform_list(idx, platform):
        entry["active"] = entry["id"] == acc_id


def add_account(platform: str, jar, name: str, force_active: bool = True) -> dict:
    """新增账号。force_active 时无条件设为 active（用户主动登录：扫码/捕获/粘贴）；
    非主动路径（迁移）只在当前没有有效 active 账号时接管——
    避免无效账号（如未登录浏览器捕获的匿名 cookie）顶掉已登录账号。"""
    config.ensure_dirs()
    ACCOUNTS_DIR.mkdir(parents=True, exist_ok=True)
    acc_id = uuid.uuid4().hex[:10]
    out = MozillaCookieJar(str(_acc_file(platform, acc_id)))
    for cookie in jar:
        out.set_cookie(cookie)
    out.save(str(_acc_file(platform, acc_id)), ignore_discard=True, ignore_expires=True)
    with _IDX_LOCK:
        idx = _load_index()
        _platform_list(idx, platform).append(
            {"id": acc_id, "name": name, "added": time.time(), "active": False}
        )
        if force_active:
            _set_active(idx, platform, acc_id)
        else:
            current = _active_entry(idx, platform)
            if current is None or not _entry_valid(platform, current):
                _set_active(idx, platform, acc_id)
        _save_index(idx)
    active = any(e["id"] == acc_id and e.get("active") for e in _platform_list(idx, platform))
    return {"id": acc_id, "name": name, "active": active}


def activate_account(platform: str, acc_id: str) -> bool:
    with _IDX_LOCK:
        idx = _load_index()
        for entry in _platform_list(idx, platform):
            if entry["id"] == acc_id:
                _set_active(idx, platform, acc_id)
                _save_index(idx)
                return True
    return False


def delete_account(platform: str, acc_id: str) -> bool:
    with _IDX_LOCK:
        idx = _load_index()
        entries = _platform_list(idx, platform)
        found = next((e for e in entries if e["id"] == acc_id), None)
        if not found:
            return False
        entries.remove(found)
        was_active = found.get("active")
        # 删掉 active 账号时自动切到最近添加的剩余账号
        if was_active and entries:
            latest = max(entries, key=lambda e: e.get("added") or 0)
            _set_active(idx, platform, latest["id"])
        _save_index(idx)
    _acc_file(platform, acc_id).unlink(missing_ok=True)
    return True


# ---------- 登录状态 ----------


def login_status() -> dict:
    _migrate_legacy()
    idx = _load_index()
    out = {"accounts": {}}
    for platform in ("bilibili", "youtube"):
        accounts = list_accounts(platform)
        active = next((a for a in accounts if a["active"] and a["valid"]), None)
        out[platform] = active is not None
        out["accounts"][platform] = accounts
    return out


def cookiefile_for_host(host: str) -> Path | None:
    """按域名挑 active 账号的 cookies 文件；未登录时返回 None（yt-dlp 匿名解析）。"""
    _migrate_legacy()
    host = (host or "").lower()
    platform = None
    if host == "b23.tv" or "bilibili" in host:
        platform = "bilibili"
    elif host == "youtu.be" or "youtube" in host:
        platform = "youtube"
    if platform is None:
        return None
    idx = _load_index()
    entry = _active_entry(idx, platform)
    if not entry or not _entry_valid(platform, entry):
        return None
    return _acc_file(platform, entry["id"])


# ---------- 出站域名校验（passport / nav） ----------


def _check_dns_public(host: str) -> None:
    """出站域名校验：仅允许 B 站接口域名，且解析 IP 必须全部为公网。"""
    if host not in ("passport.bilibili.com", "api.bilibili.com"):
        raise RuntimeError("出站域名不在白名单")
    addrs = {info[4][0].split("%")[0] for info in socket.getaddrinfo(host, None)}
    for addr_str in addrs:
        addr = ipaddress.ip_address(addr_str)
        if not addr.is_global:
            raise RuntimeError(f"域名解析到非公网地址：{host}")


# ---------- B 站扫码登录 ----------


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


def _bili_display_name(cookies_jar) -> str | None:
    """用刚拿到的会话 cookie 查 nav 接口取昵称；失败返回 None（不阻塞登录）。"""
    try:
        _check_dns_public("api.bilibili.com")
        cookie_map = {c.name: c.value for c in cookies_jar}
        resp = requests.get(
            "https://api.bilibili.com/x/web-interface/nav",
            headers=_HEADERS,
            cookies=cookie_map,
            timeout=10,
            allow_redirects=False,
            proxies={"http": None, "https": None},
        )
        data = (resp.json().get("data") or {})
        uname = (data.get("uname") or "").strip()
        return uname or None
    except Exception:
        return None


def poll_bili_qrcode(qrcode_key: str) -> dict:
    """轮询扫码状态；确认成功时把会话 cookie 存为新账号并自动激活。"""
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
        with _CONFIRMED_LOCK:
            if qrcode_key in _CONFIRMED_KEYS:
                return {"status": "waiting"}
            _CONFIRMED_KEYS.add(qrcode_key)
        name = _bili_display_name(resp.cookies) or "B站账号"
        account = add_account("bilibili", resp.cookies, name)
        return {"status": "confirmed", "account": account}
    return {"status": _POLL_STATUS.get(code, "waiting"), "message": payload.get("message")}


# ---------- YouTube：浏览器自动捕获 ----------

# (yt-dlp 浏览器名, 展示名, 探测目录)
_CAPTURE_BROWSERS = [
    ("chrome", "Chrome", Path.home() / "AppData/Local/Google/Chrome/User Data"),
    ("edge", "Edge", Path.home() / "AppData/Local/Microsoft/Edge/User Data"),
    ("firefox", "Firefox", Path.home() / "AppData/Roaming/Mozilla/Firefox/Profiles"),
    ("brave", "Brave", Path.home() / "AppData/Local/BraveSoftware/Brave-Browser/User Data"),
    ("vivaldi", "Vivaldi", Path.home() / "AppData/Local/Vivaldi/User Data"),
    ("opera", "Opera", Path.home() / "AppData/Roaming/Opera Software"),
]


def detect_browsers() -> list[dict]:
    return [
        {"id": bid, "label": label, "installed": root.exists()}
        for bid, label, root in _CAPTURE_BROWSERS
    ]


def _is_youtube_domain(domain: str) -> bool:
    """精确匹配 youtube.com 及其子域，排除 notyoutube.com 这类尾部巧合。"""
    d = domain.lstrip(".").lower()
    return d == "youtube.com" or d.endswith(".youtube.com")


def _youtube_cookie(c):
    """过滤掉域为空 / 值为空的 cookie（MozillaCookieJar 对畸形行容忍度高）。"""
    if not c.name or not c.value:
        return None
    return c


def capture_browser_cookies(browser_name: str) -> dict:
    """从本机浏览器读取 youtube.com 的登录 cookie，存为新账号并激活。

    浏览器正在运行时会锁住 cookie 数据库，此时给出明确的用户指引。
    """
    label = next((l for b, l, _ in _CAPTURE_BROWSERS if b == browser_name), browser_name)
    try:
        # 延迟导入：非捕获路径不加载 yt_dlp.cookies
        from yt_dlp.cookies import extract_cookies_from_browser

        quiet = logging.getLogger("boliu.capture")
        quiet.propagate = False
        quiet.addHandler(logging.NullHandler())
        jar = extract_cookies_from_browser(browser_name, logger=quiet)
    except Exception as exc:
        msg = str(exc)
        if "Could not copy" in msg or "locked" in msg.lower():
            raise RuntimeError(
                f"{label} 正在运行，cookie 数据库被锁定。请完全退出 {label}（含后台进程）后重试"
            ) from exc
        raise RuntimeError(f"读取 {label} cookies 失败：{msg[:200]}") from exc

    yt_cookies = [_youtube_cookie(c) for c in jar if _is_youtube_domain(c.domain or "")]
    yt_cookies = [c for c in yt_cookies if c]
    if not yt_cookies:
        raise RuntimeError(f"{label} 中未找到 youtube.com 的 cookie（请确认已在浏览器登录 YouTube）")
    login_names = _LOGIN_COOKIES["youtube"]
    if not any(c.name in login_names for c in yt_cookies):
        raise RuntimeError(f"{label} 中未检测到 YouTube 登录态（请先在该浏览器登录 YouTube 再导入）")
    filtered = MozillaCookieJar()
    for c in yt_cookies:
        filtered.set_cookie(c)
    name = f"{label} · {time.strftime('%m-%d %H:%M')}"
    try:
        return add_account("youtube", filtered, name)
    except OSError as exc:
        raise RuntimeError(f"保存账号失败：{exc}") from exc


def import_youtube_cookies(text: str) -> dict:
    """导入 Netscape 格式的 YouTube cookies 文本，存为新账号并激活，返回账号信息。"""
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("内容为空")
    lines = [ln for ln in cleaned.splitlines() if ln.strip() and not ln.startswith("#")]
    yt_lines = [ln for ln in lines if "\t" in ln and _is_youtube_domain(ln.split("\t")[0])]
    if not yt_lines:
        raise ValueError("未找到 youtube.com 的 cookie 条目（请用 Netscape 格式导出）")
    config.ensure_dirs()
    body = ""
    if not cleaned.startswith("# Netscape"):
        body += "# Netscape HTTP Cookie File\n"
    body += "\n".join(yt_lines) + "\n"
    jar = MozillaCookieJar()
    import tempfile, os

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tmp:
        tmp.write(body)
        tmp_path = tmp.name
    try:
        jar.load(tmp_path, ignore_discard=True, ignore_expires=True)
    finally:
        os.unlink(tmp_path)
    if not any(c.name in _LOGIN_COOKIES["youtube"] for c in jar):
        raise ValueError("cookie 中未检测到 YouTube 登录态（请导出已登录浏览器的 cookies）")
    name = "粘贴导入 · " + time.strftime("%m-%d %H:%M")
    try:
        return add_account("youtube", jar, name)
    except OSError as exc:
        raise ValueError(f"保存账号失败：{exc}") from exc
