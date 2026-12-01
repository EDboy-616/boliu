# boliu 捕流

YouTube / 哔哩哔哩视频下载工具：粘贴链接 → 选清晰度 → 自动校准音画，文件落在你的硬盘上。
本地运行（仅监听 `127.0.0.1:8765`），中文界面，无外网暴露面。

![界面截图](docs/screenshot.jpg)
![下载进度与历史](docs/screenshot-progress.jpg)

## 三步上手（Windows 10 / 11）

1. **装 Python**：到 [python.org](https://www.python.org/downloads/) 下载 3.10+，安装时务必勾选 **Add Python to PATH**。
2. **双击 `start.bat`**：首次运行会自动创建环境并安装依赖（需联网，几分钟）；完成后浏览器自动打开界面。
3. **粘贴链接 → 选清晰度 → 开始下载**。默认下载目录 `C:\Users\<用户名>\Downloads\boliu`，右上角「下载目录」可改。

> **不需要自己安装 ffmpeg**：依赖里的 imageio-ffmpeg 自带可执行文件；系统 PATH 中已有 ffmpeg 时优先用你的版本。
> 之后每次使用只需双击 `start.bat`；服务已在运行时再双击，会直接打开浏览器。

## 功能

- **两站下载**：YouTube 与哔哩哔哩网页端视频；B站支持 b23.tv 短链
- **清晰度可选**：解析出全部档位（B站官方命名 / YouTube 按分辨率与帧率），显示预估体积（视频流 + 音轨）；B站未登录时标出需登录的档位并自动选中最高可用档
- **仅音频下载**：一键切换 MP3（128 / 192 / 320 kbps），由 ffmpeg 自动转码，适合播客 / 音乐收藏
- **登录解锁**：B站扫码登录（自动取昵称命名账号）；YouTube 支持从本机浏览器一键捕获 cookies（Chrome / Edge / Firefox / Brave / Vivaldi / Opera，浏览器需先登录 YouTube 并完全退出后捕获），手动粘贴 cookies.txt 兜底。多账号管理，一键切换生效账号
- **智能链接识别**：直接粘贴分享文本（如 `【标题】https://www.bilibili.com/video/BV...?vd_source=xxx`），自动提取链接并解析
- **音画同步**：下载后 ffprobe 检测音视频 start_time 偏差，超过阈值自动 ffmpeg 重封装对齐（`-c copy`，不重编码）
- **下载队列**：2 并发、实时速度 / 剩余时间、满宽渐变进度条（下载中能量粒子、合并 / 校准斜纹滚动、完成态静态）、可取消（排队 / 下载 / 合并任意阶段都可靠生效）
- **下载历史**：终态任务自动持久化，支持打开所在文件夹、另存为、删文件、清空记录（可选连文件）
- **图形化选目录**：盘符 / 用户目录 / 桌面 / 下载快捷入口，下载目录与另存为共用
- **网络自动适配**：自动读取 Windows 系统代理；顶部指示灯实时显示两站可达性，点击重测
- **ffmpeg 内置**：imageio-ffmpeg 自带二进制，用户免安装；PATH 中的系统 ffmpeg / ffprobe 优先，ffprobe 缺失时自动降级 `ffmpeg -i` 探测
- **错误直说**：代理不通、视频受限、站点改版等错误统一翻译成中文行动提示，直接落到任务行与历史

## 常见问题

- **双击 `start.bat` 后窗口一闪而过 / 启动失败**：看窗口里的中文提示。多数是没装 Python 或安装时没勾 PATH；其次是网络访问不了 pypi.org。
- **端口 8765 被占用**：如果占用者就是 boliu，会自动打开浏览器复用；其他程序占用时会提示你关闭它。
- **B站高档位标“需登录”**：右上角「登录管理」扫码登录；登录成功后当前解析会自动刷新档位。
- **YouTube 提示要求登录验证**：在「登录管理」里从本机浏览器导入 cookies（需先完全退出该浏览器），或手动粘贴 cookies.txt。
- **解析失败、提示站点改版**：升级解析内核后重试：
  ```powershell
  .venv\Scripts\python.exe -m pip install -U yt-dlp
  ```
- **安全软件报毒**：imageio-ffmpeg 自带 ffmpeg 可执行文件，可能被误报，放行本目录即可。

## 平台支持

当前仅适配 **Windows 10 / 11**：系统代理读取（注册表）、资源管理器定位、盘符浏览均为 Windows 实现。macOS / Linux 未适配。

## 手动安装（开发）

```powershell
cd boliu
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m boliu.main    # 启动后自动打开浏览器
```

服务仅监听 `127.0.0.1:8765`，数据（cookies / 历史 / 配置）保存在 `data/`（已 gitignore）。

## 架构

```
start.bat            一键启动（首次自动建 .venv 并装依赖）
web/index.html       前端单页（原生 JS，瑞士国际主义风，无框架无构建）
src/boliu/
├── main.py          入口：FastAPI 装配 + 自动开浏览器 + 端口占用兜底
├── api.py           路由（解析 / 下载 / 历史 / 登录 / 网络 / 目录浏览 / 内核版本）
├── guard.py         URL 提取（分享文本 → 纯链接）+ 白名单 + SSRF 防护
├── resolver.py      yt-dlp 解析 → 清晰度档位 + 语义化 selector + 体积估算
├── tasks.py         下载任务队列（线程池、进度回调、取消、任务快照与中断恢复、终态写历史）
├── auth.py          多账号登录态（B站扫码 / YouTube 浏览器捕获与粘贴导入 / 切换删除）
├── netcheck.py      系统代理解析（注册表）+ 两站连通性探测
├── ffmpeg.py        ffmpeg / ffprobe 探测（PATH → 常见安装位置 → imageio-ffmpeg 内置）
├── sync.py          音画偏差检测与重封装校准（ffprobe 缺失时降级 ffmpeg）
├── logs.py          结构化日志（data/logs/ 按天滚动，保留 7 天）
├── history.py       下载历史持久化（JSON）
├── fsbrowse.py      本地目录浏览（图形化选文件夹）
└── config.py        路径与配置
tests/               unittest 单元测试
```

- 下载内核为 **yt-dlp**（Python API 调用，非 subprocess），合并由 ffmpeg 完成
- **B站用固定 format_id**（quality id 跨请求稳定），**YouTube 用 height/fps 语义化 selector**（format_id 跨请求不稳定，实测踩坑），两者均带音轨兜底，对格式集漂移免疫
- **多账号存储**：`data/accounts/` 每账号一个 cookies 文件 + `data/accounts.json` 索引（active 标记生效者），索引读写持锁并原子落盘；登录态按特征 cookie 校验（B站 SESSDATA / YouTube SID 等），匿名 cookie 不误判
- **任务快照与中断恢复**：下载中任务快照落 `data/tasks.json`，终态移除；服务重启时把遗留任务标为"中断"写进历史——下载不会凭空消失
- **内核可观测**：`/api/kernel/version` 对比 yt-dlp 当前与 PyPI 最新版本，过期时登录管理弹窗给升级指引；日志记录每个任务终态，便于事后排查

## 安全设计

- 仅监听 loopback，无外网暴露面
- 用户提交的 URL 做 scheme 校验 + 域名白名单（bilibili / b23.tv / youtube / youtu.be），拒绝 IP 字面量
- 后端自身发起的 API 请求（B站 passport）限定 https + 固定域名 + 解析后 IP 必须公网 + 禁用重定向
- 文件删除 / 另存为只针对历史记录中登记过的路径，前端无法传入任意路径

## 开发

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests   # 单元测试
```

CI：GitHub Actions 在 push / PR 时于 Windows / Linux / macOS × Python 3.10 / 3.12 六个组合跑全部单元测试（`.github/workflows/ci.yml`）。

## 路线

- [ ] pywebview 套壳为独立桌面窗口（内核零改动）
- [ ] PyInstaller 打包单 exe
- [x] ~~YouTube 会员内容：内嵌 webview 真实登录抓 cookies~~（浏览器 cookies 一键捕获已实现，webview 方案备用）

## License

[MIT](LICENSE)