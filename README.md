<div align="center">

<img src="docs/screenshot.jpg" width="560" alt="boliu 捕流界面截图" />

# boliu 捕流

### 本地运行的 YouTube / 哔哩哔哩视频下载工具。文件落在你自己的硬盘上。

**仅监听本机 · 无外网暴露面 · 无账号 · 无埋点 · ffmpeg 免安装**

<br/>

[![yt-dlp](https://img.shields.io/badge/kernel-yt--dlp-FF0000?style=for-the-badge&logo=youtubegaming&logoColor=white)](https://github.com/yt-dlp/yt-dlp)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](pyproject.toml)
[![Windows](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)](#-平台)
[![License](https://img.shields.io/badge/license-MIT-9B6BFF?style=for-the-badge&logo=opensourceinitiative&logoColor=white)](LICENSE)
[![Release](https://img.shields.io/github/v/release/EDboy-616/boliu?style=for-the-badge&logo=github&label=%E4%B8%8B%E8%BD%BD)](https://github.com/EDboy-616/boliu/releases/latest)

<br/>

[**下载 Windows 便携版**](https://github.com/EDboy-616/boliu/releases/latest) · 解压双击 `boliu.exe`，免装 Python
<br/>
源码运行：[安装 Python 3.10+](https://www.python.org/downloads/) · 双击 `start.bat`

</div>

---

粘贴链接 → 选清晰度 → 开始下载，下载完成后自动校准音画同步，文件保存到本地磁盘。中文界面，瑞士国际主义风格。

boliu 是**本地单机下载器**：服务只监听 `127.0.0.1:8765`，cookies / 历史 / 配置全部存在本机 `data/` 目录，没有任何云端服务。

---

## 🌐 关于「在线体验」

**不提供在线下载版，这是刻意设计。**

- 下载任务必须在你的电脑上跑，文件才能落进你的硬盘；放在服务器上就变成网盘代下。
- cookies / 登录态不出本机，公开服务没有可信的托管方式。
- 公开下载站还要承担带宽、滥用与版权风险，和这个项目的目标相反。

浏览项目时可以先看下面的界面截图；想实际使用，下载下方的 Windows 便携版，解压即用。

---

## 🖼 界面截图

<table>
<tr>
<td width="50%" align="center">

![下载进度与历史](docs/screenshot-progress.jpg)

**下载队列与历史**：满宽渐变进度条，下载中能量粒子、合并 / 校准斜纹滚动、完成态静态

</td>
<td width="50%" align="center">

![界面截图](docs/screenshot.jpg)

**主界面**：粘贴链接、清晰度档位（含预估体积）、三行式进度行

</td>
</tr>
</table>

---

## ✨ 功能

<table>
<tr>
<td width="25%" valign="top">

### 📥 下载
- YouTube / 哔哩哔哩，B站支持 b23.tv 短链
- 仅音频模式：MP3（128 / 192 / 320 kbps）
- 2 并发队列，实时速度与剩余时间
- 排队 / 下载 / 合并任意阶段可靠取消

</td>
<td width="25%" valign="top">

### 🎞 清晰度
- 解析全部档位：B站官方命名 / YouTube 按分辨率与帧率
- 显示预估体积（视频流 + 音轨）
- B站未登录时标出需登录档位，自动选中最高可用档
- 直接粘贴分享文案，自动提取链接

</td>
<td width="25%" valign="top">

### 🔐 登录
- B站扫码登录，自动取昵称命名账号
- YouTube 从本机浏览器一键捕获 cookies（Chrome / Edge / Firefox / Brave / Vivaldi / Opera）
- 手动粘贴 cookies.txt 兜底
- 多账号管理，一键切换生效账号

</td>
<td width="25%" valign="top">

### 🗂 文件
- 下载历史自动持久化
- 打开所在文件夹 / 另存为 / 删文件 / 清空记录
- 图形化选目录：盘符、用户目录、桌面、下载快捷入口
- 音画偏差自动 ffmpeg 重封装对齐（`-c copy`，不重编码）

</td>
</tr>
</table>

### 🛡 可靠性与安全

| 机制 | 行为 |
|---|---|
| 任务快照恢复 | 下载中任务快照落 `data/tasks.json`，服务重启后遗留任务标「中断」写进历史——下载不会凭空消失 |
| 内核版本检查 | 对比当前 yt-dlp 与 PyPI 最新版，过期时界面给出升级指引（不自动改用户环境） |
| 系统代理自动适配 | 自动读取 Windows 系统代理供 yt-dlp 使用；B站登录请求显式直连。顶部指示灯实时显示两站可达性 |
| 仅监听 loopback | 无外网暴露面；用户提交 URL 过 scheme 校验 + 域名白名单 + 拒绝 IP 字面量 |
| 出站请求防护 | 后端自发的 API 请求限定 https + 固定域名 + 解析 IP 必须公网 + 禁用重定向 |
| 文件操作白名单 | 删除 / 另存为只针对历史记录中登记过的路径，前端无法传入任意路径 |
| 错误直说 | 代理不通、视频受限、站点改版等错误统一翻译成中文行动提示，直接落到任务行与历史 |
| 结构化日志 | 按天滚动落 `data/logs/`，保留 7 天；每个任务终态必留一行 |

---

## 🚀 快速开始（Windows 10 / 11）

### 方式一：便携版（推荐）

**系统要求**：Windows 10 / 11 x64。

1. 打开 [Releases](https://github.com/EDboy-616/boliu/releases/latest)，下载最新的 `boliu-v*-win64.zip`。需要校验完整性时，同时下载同名 `.sha256` 文件。
2. （可选）在 PowerShell 7 中校验：

   ```powershell
   (Get-FileHash .\boliu-v0.1.0-win64.zip -Algorithm SHA256).Hash.ToLower()
   # 与 .sha256 文件里的值逐字符对比
   ```

3. 解压到任意**可写**目录，不要放进 `C:\Program Files`（程序要在同级写 `data\`）。
4. 双击 `boliu.exe`。浏览器会自动打开 `http://127.0.0.1:8765/`；**保持命令行窗口开着，关闭即退出服务**。
5. 粘贴 B站 / YouTube 链接 → 选清晰度 → 开始下载。

便携版的数据全部在同目录 `data\`（cookies / 历史 / 配置 / 日志）。**升级**时保留 `data\`，用新版本文件覆盖程序即可；**卸载**直接删除整个文件夹。

首次运行若被 SmartScreen 拦截，选择「更多信息 → 仍要运行」（安装包未做代码签名，属正常提示）。

### 方式二：源码运行（开发）

1. **装 Python**：到 [python.org](https://www.python.org/downloads/) 下载 3.10+，安装时务必勾选 **Add Python to PATH**。
2. **双击 `start.bat`**：首次运行自动创建虚拟环境并安装依赖（需联网，几分钟），完成后浏览器自动打开界面。
3. **粘贴链接 → 选清晰度 → 开始下载**。默认下载目录 `C:\Users\<用户名>\Downloads\boliu`，右上角「下载目录」可改。

> **不需要安装 ffmpeg**：依赖里的 imageio-ffmpeg 自带可执行文件；系统 PATH 中已有 ffmpeg 时优先用你的版本。
> 之后每次使用只需双击 `start.bat`；服务已在运行时再双击，会直接打开浏览器复用。

### 手动安装（开发）

```powershell
cd boliu
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m boliu.main    # 启动后自动打开浏览器
```

服务仅监听 `127.0.0.1:8765`，数据（cookies / 历史 / 配置）保存在 `data/`（已 gitignore）。

---

## 📦 Releases 与更新

每个 `v*` tag 会自动构建 Windows 便携包并发布到 [Releases](https://github.com/EDboy-616/boliu/releases)：

| 文件 | 说明 |
|---|---|
| `boliu-vX.Y.Z-win64.zip` | Windows 10 / 11 x64 便携包；解压后双击 `boliu.exe` |
| `boliu-vX.Y.Z-win64.zip.sha256` | SHA256 校验值（LF 换行，Windows / macOS / Linux 均可校验） |

**版本策略**：`v主版本.次版本.修订号`。当前最新：`v0.1.0`。

- **更新**：下载新 zip，解压覆盖程序文件，保留 `data\` 即可。目前没有自动更新器，需要手动下载。
- **卸载**：删除整个便携目录即可；程序不写注册表，也不往系统目录塞文件。

维护者发布新版本：

```powershell
git tag v0.1.1
git push origin v0.1.1
```

GitHub Actions 会依次运行单元测试、用 PyInstaller 构建便携包、上传 zip 与 `.sha256`（`.github/workflows/release.yml`）。

---

## 🏗 架构

- **前端单页**：`web/index.html` 是唯一前端文件，原生 JS 无框架无构建，瑞士国际主义风格（白底、黑红线、大号黑体标题）。弹窗为自制组件，不用浏览器原生对话框。
- **后端模块化**：FastAPI 路由 + 13 个功能模块，各管一段（解析 / 队列 / 登录 / 网络 / 校准）。
- **下载内核为 yt-dlp**：Python API 调用（非 subprocess），合并由 ffmpeg 完成。
- **B站 / YouTube 两套格式策略**：B站用固定 `format_id`（quality id 跨请求稳定），YouTube 用 height/fps 语义化 selector + 三级 fallback（format_id 跨请求不稳定，实测踩坑）。两者均带音轨兜底，对格式集漂移免疫。

```
start.bat            一键启动（首次自动建 .venv 并装依赖）
web/index.html       前端单页（原生 JS，瑞士国际主义风）
src/boliu/
├── main.py          入口：FastAPI 装配 + 自动开浏览器 + 端口占用兜底
├── api.py           路由（解析 / 下载 / 历史 / 登录 / 网络 / 目录 / 内核版本）
├── guard.py         URL 提取（分享文本 → 纯链接）+ 白名单 + SSRF 防护
├── resolver.py      yt-dlp 解析 → 清晰度档位 + 语义化 selector + 体积估算
├── tasks.py         下载任务队列（线程池、进度回调、取消、中断恢复、写历史）
├── auth.py          多账号登录态（B站扫码 / YouTube 浏览器捕获 / 切换删除）
├── netcheck.py      系统代理解析（注册表）+ 两站连通性探测
├── ffmpeg.py        ffmpeg / ffprobe 探测（PATH → 常见位置 → imageio-ffmpeg 内置）
├── sync.py          音画偏差检测与重封装校准
├── logs.py          结构化日志（data/logs/ 按天滚动）
├── history.py       下载历史持久化（JSON）
├── fsbrowse.py      本地目录浏览（图形化选文件夹）
└── config.py        路径与配置
tests/               unittest 单元测试（65 个用例）
```

---

## 🧪 测试

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests   # 全部单元测试
.venv\Scripts\python.exe -m unittest tests.test_resolver # 单个模块
```

CI：GitHub Actions 在 push / PR 时于 **Windows / Linux × Python 3.10 / 3.12** 四个组合跑全部单元测试（`.github/workflows/ci.yml`）。macOS 不在阻塞矩阵里（runner 排队不可用，产品层也未适配）。发布：push `v*` tag 触发 `.github/workflows/release.yml`，自动构建 Windows 便携包并上传 Release。

---

## 📱 平台

| 平台 | 状态 |
|---|---|
| **Windows 10 / 11** | **当前唯一正式适配平台**。系统代理读取（注册表）、资源管理器定位、盘符浏览均为 Windows 实现 |
| macOS / Linux | 未适配（CI 已在两系统跑通测试，产品层尚未适配） |

---

## ❓ 常见问题

**双击 `start.bat` 后窗口一闪而过 / 启动失败？**
看窗口里的中文提示。多数是没装 Python 或安装时没勾 PATH；其次是网络访问不了 pypi.org。

**端口 8765 被占用？**
如果占用者就是 boliu，会自动打开浏览器复用；其他程序占用时会提示你关闭它。

**B站高档位标「需登录」？**
右上角「登录管理」扫码登录；登录成功后当前解析会自动刷新档位。

**YouTube 提示要求登录验证？**
在「登录管理」里从本机浏览器导入 cookies（需先完全退出该浏览器），或手动粘贴 cookies.txt。

**解析失败、提示站点改版？**
升级解析内核后重试：

```powershell
.venv\Scripts\python.exe -m pip install -U yt-dlp
```

**安全软件报毒？**
便携版的 `boliu.exe` 由 PyInstaller 打包、未做代码签名，imageio-ffmpeg 又自带 ffmpeg 二进制，两者都可能被误报。确认来源是本仓库 Releases 后放行整个目录即可。

**有网页版 / 在线版吗？**
没有。boliu 是本地单机工具：下载任务在你自己的电脑上执行，文件与 cookies 都不经过服务器。公开在线版既不符合这个设计，也会带来带宽、滥用和版权风险。浏览时可以先看截图，实际使用请下载便携版。

**便携版怎么更新？卸载会留下什么？**
下载新 zip，解压后覆盖程序文件，保留同目录的 `data\` 即可；没有自动更新器。卸载直接删除整个文件夹，不写注册表、不往系统目录塞文件。

**双击 `boliu.exe` 没反应 / 窗口一闪而过？**
便携版依赖解压目录的写权限。不要放在 `C:\Program Files`；如果同目录已有 boliu 在运行，再双击会复用现有服务并尝试打开浏览器。

**我的数据存在哪？**
全部在本机：便携版在同目录 `data\`，源码版在仓库的 `data/`（cookies / 历史 / 配置 / 日志），已 gitignore，不进仓库。

---

## 🧭 路线

- [ ] pywebview 套壳为独立桌面窗口（内核零改动）
- [x] ~~PyInstaller 打包单 exe~~ → 已实现 Windows 便携包（onedir zip，Releases 分发）
- [x] ~~YouTube 会员内容：内嵌 webview 真实登录抓 cookies~~（浏览器 cookies 一键捕获已实现，webview 方案备用）

---

## 📄 许可证

[MIT](LICENSE) © 2026 EDboy-616。

下载内核 [yt-dlp](https://github.com/yt-dlp/yt-dlp)（Unlicense）、合并与转码依赖 [ffmpeg](https://ffmpeg.org)（LGPL/GPL），均为外部独立项目。

---

<div align="center">

[MIT](LICENSE) © 2026 EDboy-616 · 用 🌊 维护

</div>
