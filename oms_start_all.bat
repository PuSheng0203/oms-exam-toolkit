@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
if exist "python_exe.txt" set /p PY=<python_exe.txt
"%PY%" oms_bypass.py --restart --verbose --with-stealth --with-watch --with-auto
