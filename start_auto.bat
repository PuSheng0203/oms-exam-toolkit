@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "PY=python"
if exist "python_exe.txt" set /p PY=<python_exe.txt
"%PY%" auto_exam.py --config config.json --next
pause
