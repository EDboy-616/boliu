# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

boliu 捕流 — 本地运行的 YouTube / 哔哩哔哩视频下载工具（中文界面）。FastAPI 后端 + 原生 JS 单页前端，下载内核为 yt-dlp（Python API 调用，非 subprocess），合并依赖 ffmpeg（PATH 优先，找不到时用 imageio-ffmpeg 内置二进制）。

## 常用命令

```powershell
# 日常使用（Windows）：双击 start.bat；首次自动建 .venv 并安装依赖，之后直接启动

# 安装（开发模式）
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .

# 启动（监听 127.0.0.1:8765，自动打开浏览器）
.venv\Scripts\python.exe -m boliu.main

# 运行全部单元测试（unittest，非 pytest）
.venv\Scripts\python.exe -m unittest discover -s tests

# 运行单个测试模块
.venv\Scripts\python.exe -m unittest tests.test_resolver
```

数据（cookies / 历史 / 配置）存于 `data/`（已 gitignore）。

## 架构

请求流：`web/index.html`（前端单页，无框架无构建）→ `api.py`（FastAPI 路由，前缀 `/api`）→ 各功能模块。`main.py` 仅做装配与启动（端口被占用时先探 `/api/health`：是 boliu 就打开浏览器复用，否则中文报错退出）。日志经 `logs.setup()` 初始化（滚动文件落 `data/logs/`，保留 7 天）。

核心模块分工：

- **guard.py** — 用户提交的文本先过 `guard.extract_url()`（从分享文案混排文本中提取第一个白名单内 URL），再过 `guard.validate_video_url()`（scheme / 域名白名单 / 拒绝 IP 字面量）；后端自身出站请求过 `validate_outbound_url()`（仅 https + B站接口域名 + 解析 IP 必须公网）。新增涉及外部 URL / 请求的功能时沿用这套校验。
- **resolver.py** — 解析视频元数据与清晰度档位，生成下载 selector。**关键约束**：B站用固定 `format_id`（quality id 跨请求稳定），YouTube 必须用 height/fps 语义化 selector + 三级 fallback（YouTube 的 format_id 跨请求不稳定，解析与下载是两次独立解析）。selector 均含音轨兜底。改动此处时保留这一设计。
- **tasks.py** — `TaskManager` 线程池队列（2 并发），进度经 `_update` 回写带锁的任务字典；终态（完成/失败/取消）统一写入 history。取消机制靠 progress hook 中检查 `_cancels` 抛 `DownloadCancelled`。**任务快照**：create 时写 `data/tasks.json`，终态移除；`__init__` 调 `recover_interrupted()` 把重启后遗留的非终态任务标"中断"落历史——下载不会凭空消失。ffmpeg 用 `_locate_ffmpeg()` 探测（PATH → 常见安装位置 → imageio-ffmpeg 内置，见 ffmpeg.py），传 `ffmpeg_location` 给 yt-dlp；yt-dlp 常见英文报错经 `_friendly_error()` 翻译成中文行动提示。仅音频模式（`audio_only`）走 `bestaudio` + `FFmpegExtractAudio` 转 MP3，码率限制 64–320k，跳过音画校准。
- **ffmpeg.py** — ffmpeg / ffprobe 探测统一入口：PATH → 常见安装位置 → imageio-ffmpeg 自带二进制（PyPI 依赖，用户免装 ffmpeg）。imageio-ffmpeg 不含 ffprobe，sync 自动降级 `ffmpeg -i`。
- **logs.py** — 结构化日志统一入口：滚动文件落 `data/logs/boliu.log`（按天滚动，保留 7 天），控制台仅 WARNING 以上。`main.py` 在 import api 前调 `logs.setup()`（保证 TaskManager 的启动恢复也进日志）；业务代码用 `logs.get("模块名")` 取子 logger，任务终态必留一行。
- **netcheck.py** — 系统代理（Windows 注册表）自动读取：有代理则 yt-dlp 与 YouTube 请求都走代理；B站 passport 请求显式禁代理直连。无用户配置项，这是有意设计。
- **auth.py** — 多账号登录态管理：每平台多账号（`data/accounts/` 每账号一个 cookies 文件 + `data/accounts.json` 索引，active 标记生效者）。B站扫码登录（passport 二维码 + nav 接口取昵称，同 qrcode_key 并发确认去重）；YouTube 支持从本机浏览器自动捕获 cookies（yt-dlp 能力，浏览器运行中会锁库需提示退出）与手动粘贴 cookies.txt 兜底。登录态校验按登录特征 cookie（B站 SESSDATA / YouTube SID 等），不能只看"有无 cookie"（浏览器匿名 cookie 也会存在）。`add_account(force_active)`：主动登录强制切换，迁移等被动路径仅在无有效 active 时接管。索引读写全程持 `_IDX_LOCK` 且原子落盘；旧版单账号 cookies.txt 启动时自动迁移（`_migrate_legacy`）。
- **sync.py** — 下载完成后 ffprobe 检测音视频 start_time 偏差，超 0.08s 用 ffmpeg `-c copy` 重封装修正（不重编码）。ffprobe 缺失时降级用 `ffmpeg -i` 解析流信息；subprocess 显式 UTF-8（中文文件名在 GBK 系统解码会崩）。
- **history.py / config.py / fsbrowse.py** — 历史持久化（JSON）、路径配置、本地目录浏览（前端图形化选目录）。

## 内核版本管理

`pyproject.toml` 的 yt-dlp 下限**随最新稳定版走**（B站/YouTube 前端一变老版即失效）。`/api/kernel/version` 对比当前与 PyPI 最新版本；前端登录管理弹窗底部显示结果，过期时提供"复制升级命令"（不自动改用户环境）。yt-dlp 发新版时手动更新下限。

## 安全设计（不可回退的约定）

- 仅监听 loopback，无外网暴露面
- 文件删除 / 另存为只允许针对历史记录中登记过的路径，前端不能传任意路径
- 前端无法通过 API 绕过 guard 校验下载任意站点

## 前端

`web/index.html` 是唯一前端文件（约 1100 行，含 CSS/JS）。瑞士国际主义风格（白底、黑红线、大号黑体标题），中文文案。改 UI 时保持该风格与既有 CSS 变量（`--red: #e30613` 等）。弹窗为自制组件，不用浏览器原生对话框。

进度条语义：队列与历史行是**三行式**布局（标题 / 满宽进度条 / 数值与操作），条体 18px、直角、品牌渐变 `--bar-grad`（深红 → 品牌红 → 橙红）。队列行按任务 id 原地更新 DOM（`queueRows`），轮询 1s、宽度过渡 1.05s linear——**不要改回每轮重建行**，新节点没有旧宽度，transition 永远不生效，表现为跳变。**动效只属于进行中**（`.running` 下载中 = 能量粒子 `qenergy`，合并 / 校准 = 斜纹滚动 `qindet`）；**完成态一律静态**（`.done`/`.hist-done` 满条渐变，无动画无过渡）。改样式或动画时保持这些区分。

## 代码风格

- Python：类型注解齐全，docstring 用中文说明设计意图（尤其是"为什么这样做"的踩坑记录）
- 错误信息面向用户展示，用中文直接落任务行（"连接不通直说"原则）
