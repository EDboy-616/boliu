# boliu 捕流

流媒体视频下载工具：YouTube / 哔哩哔哩网页端视频下载，可选清晰度，下载后自动音画同步。

**捕流**：捕 — 捕捉视频流的下载动作；流 — 流媒体（YouTube / B站的视频本质都是流）。拼写上 `bo` 与 B站（bilibili）呼应，`liu` 即"流"，双关。

## 功能

- **两站下载**：YouTube 与哔哩哔哩网页端视频；B站支持 b23.tv 短链
- **清晰度可选**：解析出全部档位（B站官方命名：1080P 高码率 / 杜比视界等；YouTube 按分辨率/帧率），显示预估下载体积（视频流 + 音轨），未登录时标注"需登录"档位
- **登录解锁**：B站扫码登录（passport 二维码接口，cookies 本地保存，支持退出）；YouTube 走 cookies.txt 导入（Google 不允许第三方程序化登录），用于年龄限制 / 会员内容
- **音画同步**：下载后 ffprobe 检测音视频 start_time 偏差，超过阈值自动 ffmpeg 重封装对齐（`-c copy`，不重编码）
- **下载队列**：2 并发、实时速度 / 剩余时间、粒子流动画进度条、可取消；合并 / 校准阶段脉冲呼吸提示
- **下载历史**：终态任务自动持久化（完成 / 失败 / 取消留痕，同文件去重），支持打开所在文件夹、另存为、删文件、清空记录（可选连文件）
- **图形化选目录**：后端目录浏览 API + 前端文件夹浏览器（盘符 / 用户目录 / 桌面 / 下载快捷入口，过滤隐藏系统目录），下载目录与另存为共用
- **网络自动适配**：自动读取 Windows 系统代理（注册表），YouTube 走代理、B站强制直连，无用户配置项；顶部指示灯实时显示两站可达性（hover 显示延迟 / 代理详情，点击重测）
- **连接不通直说**：代理不通 / 视频受限 / 格式不可用，错误信息直接落到任务行与历史

## 快速开始

依赖：Python 3.10+（建议 3.12+）、ffmpeg 在 PATH（B站高清晰度与 YouTube 均为音视频分离流，合并必需）。

```powershell
cd boliu
py -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m boliu.main    # 启动后自动打开浏览器
```

服务仅监听 `127.0.0.1:8765`，数据（cookies / 历史 / 配置）保存在 `data/`（已 gitignore）。

## 架构

```
web/index.html        前端单页（原生 JS，瑞士国际主义风，无框架无构建）
src/boliu/
├── main.py           入口：FastAPI 装配 + 自动开浏览器
├── api.py            路由（解析 / 下载 / 历史 / 登录 / 网络 / 目录浏览）
├── guard.py          URL 白名单 + SSRF 防护（scheme / 域名 / 解析 IP 边界）
├── resolver.py       yt-dlp 解析 → 清晰度档位 + 语义化 selector + 体积估算
├── tasks.py          下载任务队列（线程池、进度回调、取消、终态写历史）
├── auth.py           B站扫码登录 / YouTube cookies 导入 / 退出
├── netcheck.py       系统代理解析（注册表）+ 两站连通性探测
├── sync.py           音画偏差检测与重封装校准
├── history.py        下载历史持久化（JSON）
├── fsbrowse.py       本地目录浏览（图形化选文件夹）
└── config.py         路径与配置
tests/                unittest 单元测试
```

- 下载内核为 **yt-dlp**（Python API 调用，非 subprocess），合并由 ffmpeg 完成
- **B站用固定 format_id**（quality id 跨请求稳定），**YouTube 用 height/fps 语义化 selector**（format_id 跨请求不稳定，实测踩坑），两者均带音轨兜底，对格式集漂移免疫

## 安全设计

- 仅监听 loopback，无外网暴露面
- 用户提交的 URL 做 scheme 校验 + 域名白名单（bilibili / b23.tv / youtube / youtu.be），拒绝 IP 字面量
- 后端自身发起的 API 请求（B站 passport）限定 https + 固定域名 + 解析后 IP 必须公网 + 禁用重定向
- 文件删除 / 另存为只针对历史记录中登记过的路径，前端无法传入任意路径

## 开发

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests   # 单元测试
```

## 路线

- [ ] pywebview 套壳为独立桌面窗口（内核零改动）
- [ ] PyInstaller 打包单 exe
- [ ] YouTube 会员内容：内嵌 webview 真实登录抓 cookies
