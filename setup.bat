@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo === OMS 工具初始化 ===
where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 没找到 Python。请先安装 Python 3.12 x64，并勾选 Add python.exe to PATH。
  pause
  exit /b 1
)
python setup.py
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo 初始化失败，错误码：%RC%
)
pause
exit /b %RC%
