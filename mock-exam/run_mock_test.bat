@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

rem ============================================================
rem  OMS Mock Exam 一键自检
rem  用法：run_mock_test.bat [场景]
rem    场景：默认(单题单页) / multi(一页多题) / autosave(保存后自动切题)
rem          autoopt(选项后自动切题) / ratelimit(限速提示) / wrong(mock 故意答错)
rem ============================================================

set "SCENARIO=%~1"
set "QUERY="
set "AIMODE=correct"
if /i "%SCENARIO%"=="multi"     set "QUERY=&layout=multi"
if /i "%SCENARIO%"=="autosave"  set "QUERY=&autoswitch=save"
if /i "%SCENARIO%"=="autoopt"   set "QUERY=&autoswitch=option"
if /i "%SCENARIO%"=="ratelimit" set "QUERY=&ratelimit=1"
if /i "%SCENARIO%"=="wrong"     set "AIMODE=wrong"
if /i "%SCENARIO%"=="help" goto :usage

set "MOCK_PORT=18010"
set "CDP_PORT=9333"
set "PROFILE=%TEMP%\oms-mock-profile"
set "ROOT=%~dp0.."
set "PY=python"
if exist "%ROOT%\python_exe.txt" set /p PY=<"%ROOT%\python_exe.txt"

echo [mock] Python: %PY%
"%PY%" -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 8) else 1)" >nul 2>&1
if errorlevel 1 (
  echo [错误] 未找到可用的 Python，请先安装 Python 3.12 或运行 ..\setup.bat。
  goto :fail
)
"%PY%" -c "import websocket" >nul 2>&1
if errorlevel 1 (
  echo [错误] 缺少 websocket-client，请先运行 ..\setup.bat 或 pip install websocket-client。
  goto :fail
)

rem ---------- 清理上一轮残留 ----------
call :cleanup

rem ---------- 启动 mock 服务（静态页 + 固定答案 API） ----------
echo [mock] 启动 mock 服务: http://127.0.0.1:%MOCK_PORT%/index.html  (mode=%AIMODE%)
start "OMS Mock Server" /min "%PY%" mock_ai.py --port %MOCK_PORT% --mode %AIMODE%

set "TRIES=0"
:wait_health
call :check_health
if not errorlevel 1 goto :health_ok
set /a TRIES+=1
if %TRIES% GEQ 25 (
  echo [错误] mock 服务未在预期时间内就绪，请查看最小化的 "OMS Mock Server" 窗口。
  goto :fail
)
ping -n 2 127.0.0.1 >nul
goto :wait_health
:health_ok
echo [mock] mock 服务就绪。

rem ---------- 启动带调试端口的浏览器 ----------
set "BROWSER="
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe" set "BROWSER=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER (
  echo [错误] 未找到 Edge 或 Chrome。请手动用浏览器打开 http://127.0.0.1:%MOCK_PORT%/index.html 并加 --remote-debugging-port=%CDP_PORT%。
  goto :fail
)

echo [mock] 启动浏览器: %BROWSER%
start "" "%BROWSER%" --remote-debugging-port=%CDP_PORT% --user-data-dir="%PROFILE%" --no-first-run --no-default-browser-check --disable-features=msEdgeFirstRunExperience --window-size=1100,960 "http://127.0.0.1:%MOCK_PORT%/index.html?run=%RANDOM%%QUERY%"

set "TRIES=0"
:wait_cdp
call :check_cdp
if not errorlevel 1 goto :cdp_ok
set /a TRIES+=1
if %TRIES% GEQ 25 (
  echo [错误] 浏览器调试端口 %CDP_PORT% 未就绪，或考试页未加载成功。
  goto :fail
)
ping -n 2 127.0.0.1 >nul
goto :wait_cdp
:cdp_ok
echo [mock] 浏览器调试端口就绪。

rem ---------- 运行自动答题脚本 ----------
echo.
echo [mock] 运行 auto_exam.py --next --submit --max-questions 8
echo ------------------------------------------------------------
"%PY%" "%ROOT%\auto_exam.py" --config mock_config.json --next --submit --max-questions 8 --interval 1
echo ------------------------------------------------------------
echo.

rem ---------- 校验页面结果 ----------
"%PY%" verify_result.py --port %CDP_PORT% --prefer 127.0.0.1:%MOCK_PORT%
set "VERIFY=%errorlevel%"
echo.
if "%VERIFY%"=="0" (
  echo [mock] 结果：全部正确，自动答题链路通过。
) else (
  echo [mock] 结果：未交卷或存在错题，请查看上方输出与浏览器页面。 ^(场景 wrong 时属预期^)
)
echo [mock] 浏览器保持打开，可查看页面与结果面板；按任意键结束并清理 mock 进程。
pause >nul
call :cleanup
exit /b 0

:usage
echo 用法: run_mock_test.bat [场景]
echo   默认        单题单页，无自动切题
echo   multi       一页多题（每页 4 题）
echo   autosave    保存后自动切到下一题
echo   autoopt     点选选项后自动切题
echo   ratelimit   模拟 "您访问得太快" 限速提示
echo   wrong       mock AI 故意答错（验证判分）
exit /b 0

:check_health
"%PY%" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:18010/health', timeout=2)" >nul 2>&1
exit /b %errorlevel%

:check_cdp
"%PY%" -c "import json,urllib.request as u; d=json.load(u.urlopen('http://127.0.0.1:9333/json',timeout=2)); raise SystemExit(0 if any('127.0.0.1:18010' in (t.get('url') or '') for t in d) else 1)" >nul 2>&1
exit /b %errorlevel%

:cleanup
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { ($_.Name -match '^(msedge|chrome)\.exe$' -and $_.CommandLine -like '*oms-mock-profile*') -or ($_.Name -match '^python' -and $_.CommandLine -like '*mock_ai.py*--port 18010*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
exit /b 0

:fail
echo.
pause
call :cleanup
exit /b 1
