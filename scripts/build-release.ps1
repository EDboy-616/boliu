#Requires -Version 7.0
<#
.SYNOPSIS
    构建 Windows 便携版 zip（PyInstaller onedir）。
.DESCRIPTION
    版本号优先取 -Version 参数（CI 里来自 tag），否则读 pyproject.toml。
    产物：dist/boliu-v<版本>-win64.zip 和同名 .sha256。
#>
param(
    [string]$Version = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not $Version) {
    $pyproject = Get-Content "pyproject.toml" -Raw
    if ($pyproject -match '(?m)^version = "([^"]+)"') {
        $Version = $Matches[1]
    } else {
        throw "无法从 pyproject.toml 读取版本号"
    }
}
$Version = $Version.TrimStart("v")
if (-not $Version) { throw "版本号为空" }

Write-Host "[build] boliu v$Version"

# 本地优先用项目虚拟环境；CI 里没有 .venv，走 setup-python 的 python
$python = if (Test-Path ".venv\Scripts\python.exe") {
    (Resolve-Path ".venv\Scripts\python.exe").Path
} else {
    "python"
}

Remove-Item -Recurse -Force "build", "dist" -ErrorAction SilentlyContinue

& $python -m PyInstaller --noconfirm --clean packaging/boliu.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败" }

Copy-Item "packaging/portable-readme.txt" "dist/boliu/README.txt"

$zip = "dist/boliu-v$Version-win64.zip"
Compress-Archive -Path "dist/boliu" -DestinationPath $zip -CompressionLevel Optimal
if ($LASTEXITCODE -ne 0) { throw "压缩失败" }

$hash = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
$shaLine = "$hash  $(Split-Path -Leaf $zip)`n"
# 显式 LF：sha256sum 在 WSL / Git Bash / macOS 里不会把行尾的 CR 当成文件名
[System.IO.File]::WriteAllText("$zip.sha256", $shaLine, [System.Text.Encoding]::ASCII)

$sizeMB = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host "[build] 完成：$zip（${sizeMB} MB）"
Write-Host "[build] SHA256：$hash"
