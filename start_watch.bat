@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
if exist "python_exe.txt" set /p PY=<python_exe.txt
"%PY%" watch_dump.py --out watch --port 9333 --interval 1.5 --timeout 1800
pause
