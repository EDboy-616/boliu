@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PYCMD=python"
where py >nul 2>nul && set "PYCMD=py -3"

if not exist ".venv\Scripts\python.exe" goto :install
goto :launch

:install
echo [boliu] 首次运行：创建 Python 虚拟环境（需要 Python 3.10+）...
%PYCMD% -m venv .venv
if errorlevel 1 goto :fail
echo [boliu] 安装依赖（首次需要联网，几分钟）...
".venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check >nul 2>nul
".venv\Scripts\python.exe" -m pip install -e . --disable-pip-version-check
if errorlevel 1 goto :fail

:launch
echo [boliu] 启动中，浏览器会自动打开；关闭本窗口即退出服务。
".venv\Scripts\python.exe" -m boliu.main
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo [boliu] 启动失败。请检查：
echo   1. 已安装 Python 3.10+，安装时勾选 "Add Python to PATH"
echo   2. 网络可以访问 pypi.org（公司网络或代理可能需要配置）
echo   3. 杀毒软件是否拦截了本目录的程序
echo.
pause
exit /b 1