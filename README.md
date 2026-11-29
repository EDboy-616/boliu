# boliu 捕流

流媒体视频下载工具：YouTube / 哔哩哔哩网页端视频下载，可选清晰度，下载后自动音画同步。

## 名字由来

**捕流**：捕 — 捕捉视频流的下载动作；流 — 流媒体（YouTube / B站的视频本质都是流）。
拼写上 `bo` 与 B站（bilibili）呼应，`liu` 即"流"，双关。

## 功能

1. 下载 YouTube 和哔哩哔哩网页端视频
2. 清晰度可选
3. 下载后自动音画同步（A/V sync）

## 技术路线（初定）

- 下载内核：yt-dlp（原生支持 YouTube + Bilibili，格式选择用 `-f` / `-S`）
- 清晰度选择：解析 yt-dlp 返回的 format 列表，映射为用户可读档位
- 音画同步：下载后用 ffprobe 检测 start_time / duration 偏差，必要时 ffmpeg `-ss` / `-itsoffset` 对齐或重封装

## 目录结构（规划）

```
boliu/
├── src/
├── tests/
└── README.md
```
