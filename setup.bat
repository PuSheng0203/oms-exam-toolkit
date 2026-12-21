@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === OMS 工具初始化 ===
where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 没找到 python。请先安装 Python 3.12，并勾选 Add Python to PATH。
  pause
  exit /b 1
)
for /f "delims=" %%i in ('python -c "import sys;print(sys.executable)"') do set "PY=%%i"
echo Python: %PY%
echo 正在安装依赖 frida psutil websocket-client ...
python -m pip install --quiet -i https://pypi.tuna.tsinghua.edu.cn/simple frida psutil websocket-client
for %%F in ("%PY%") do (
  copy /Y "%%~fF" "%%~dpFomslauncher.exe" >nul 2>nul
  if exist "%%~dpFomslauncher.exe" (
    echo %%~dpFomslauncher.exe> "%~dp0python_exe.txt"
  ) else (
    echo %%~fF> "%~dp0python_exe.txt"
  )
)
if not exist "config.json" (
  copy "config.example.json" "config.json" >nul
  echo 已生成 config.json，请填写 api_key 和 model。
)
echo.
echo 初始化完成。
echo 1. 编辑 config.json 填入你自己的 API Key / 模型
echo 2. 运行 test_ai.bat 验证
echo 3. 运行 oms_start_all.bat 启动
pause
