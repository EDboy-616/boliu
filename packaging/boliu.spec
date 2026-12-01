# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置（onedir）。

为什么用 onedir 而不是 onefile：
- onefile 每次启动都要解压到临时目录，启动慢，且更容易被杀软误报；
- onedir 目录直接可运行，发布时压缩成 zip 即可。
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).resolve().parent  # packaging/ 的上一级 = 仓库根

datas = [(str(ROOT / "web"), "web")]
binaries = []
hiddenimports = []

# yt-dlp 的 extractor 是动态 import，必须全量收集；
# imageio-ffmpeg 内含 ffmpeg 二进制，也要按包数据一起打进去。
for package in ("yt_dlp", "imageio_ffmpeg", "uvicorn", "qrcode"):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="boliu",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="boliu",
)
