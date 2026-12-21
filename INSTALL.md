# 安装与使用说明

## 1. 先下载安装必需软件

请先从官方来源安装以下软件。发布包不包含 Python 安装器或 OMS 客户端：

1. **Python 3.12 x64**：打开 [Python 官方 Windows 下载页](https://www.python.org/downloads/windows/)，选择 Python 3.12.x 64-bit 安装器。安装第一页勾选 `Add python.exe to PATH`，再完成安装。
2. **OMS 考试客户端 v2.1.3**：打开 [OMS 官方客户端下载页](https://oms.pintia.cn/download-oms-client)，下载并安装 Windows 客户端。
3. 准备自己有权使用的 LLM API Key，或确认本机 OpenAI 兼容 API 服务可用。

安装完 Python 后，打开新的 PowerShell 窗口运行：

```powershell
python --version
```

应显示 `Python 3.12.x`。如果提示找不到 `python`，重新运行 Python 安装器并选择 Modify，启用 `Add Python to environment variables`，然后重新打开 PowerShell。

## 2. 依赖安装

Python 依赖 `frida`、`psutil`、`websocket-client` 由下方的 `setup.bat` 自动安装。

### 自动安装

```bat
setup.bat
```

`setup.bat` 会调用独立的 `setup.py`，避免批处理里的复杂括号/引号解析问题。初始化脚本会：
1. 检查当前解释器为 Python 3.12；
2. 执行 `python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple frida psutil websocket-client`；
3. 把 Python 可执行文件复制为 `omslauncher.exe`（避免 `python.exe` 被进程黑名单命中），路径写入 `python_exe.txt`；
4. 用 `config.example.json` 生成 `config.json`（如果不存在）。

### 手动安装

```bat
python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple frida psutil websocket-client
copy config.example.json config.json
```

## 2.5 先跑 mock 自检（不接触真实 OMS，建议）

装好依赖后，先用本地 mock 考试页确认自动答题链路正常，不需要 OMS 账号，也不会调用真实考试接口：

1. 双击 `mock-exam\run_mock_test.bat`；
2. 脚本会自动启动 mock 服务（`http://127.0.0.1:18010`）、带调试端口的 Edge/Chrome 和 `auto_exam.py`，最后打印校验结果；
3. 看到 `[verify] 得分：8 / 8` 和 `[mock] 结果：全部正确，自动答题链路通过。` 即通过；
4. 其他场景：`run_mock_test.bat multi` / `autosave` / `autoopt` / `ratelimit` / `wrong`。

详见 `mock-exam\README.md`。

## 3. 初始化配置

1. 双击 `open_config.bat`（等价于用记事本打开 `config.json`）。
2. 填写 `api_key` 和 `model`，`api_base` 要与服务商匹配：
   - DeepSeek：`https://api.deepseek.com/v1`，`model` 如 `deepseek-chat`；
   - 火山方舟：`https://ark.cn-beijing.volces.com/api/v3`，`model` 填自己账号可用的模型 ID。
3. 保存。

## 3. 启动/运行

### 推荐：一键启动

```bat
oms_start_all.bat
```

执行流程：
1. 以管理员权限重启自身（UAC 点“是”）；
2. 设置 `QTWEBENGINE_REMOTE_DEBUGGING=9333` 并启动 `OMSClient.exe`；
3. Frida 附加，Hook `Qt6WebSockets.dll!QWebSocket::sendBinaryMessage`；
4. 启动 `inject_stealth.py`、`watch_dump.py`、`auto_exam.py`；
5. 等待扫码。

### 只启动绕过

```bat
oms_bypass_only.bat
```

### 单独运行组件

```bat
start_watch.bat
start_auto.bat
omslauncher.exe oms_cdp.py list
omslauncher.exe oms_bypass.py --attach-only
```

> `oms_start_all.bat` 会先结束已有的 OMSClient；扫码登录成功后不要再运行它，否则会掉回扫码页。

## 4. 验证步骤

1. **API 验证**：
   ```bat
   test_ai.bat
   ```
   看到 `AI OK: OK` 即成功。

2. **绕过验证**：
   查看 `oms_bypass.log`，应包含：
   - `WebSocket hooks installed`
   - `DevTools 就绪: http://127.0.0.1:9333/json`
   - `Client registered`（来自 OMSClient 自身日志）

3. **解析器自检**：
   ```bat
   omslauncher.exe oms_bypass.py --test
   ```
   看到 `PARSER TEST OK`。

4. **页面验证**：
   ```bat
   omslauncher.exe oms_cdp.py list
   omslauncher.exe oms_cdp.py eval "location.href"
   ```

## 5. 常见错误排查

| 现象 | 可能原因 | 处理 |
|---|---|---|
| `找不到 ... OMSClient.exe` | 未安装或路径不同 | 设置环境变量 `OMS_CLIENT_EXE`，或 `--exe "完整路径"` |
| “配置网络限制失败” | 非管理员启动 | 用管理员权限运行 `oms_start_all.bat`，UAC 点“是” |
| `test_ai.bat` 401/403 | API Key/地址/模型不匹配 | 核对 `api_base`、`api_key`、`model`；见 `SECURITY.md` |
| `Connection refused 127.0.0.1:9333` | 绕过未启动/端口被占 | 看 `oms_bypass.log` 是否有 `DevTools 就绪`；改 `port` 并重新生成 `config.json` |
| `extract failed: Connection to remote host was lost` | 页面跳转或客户端关闭 | 重新启动 `oms_start_all.bat`；必要时等页面加载后重试 |
| “您访问得太快啦” | 页面限速 | 脚本会自动等 10 秒；不要手动连点 |
| “不可提交与上次提交完全一样的答案” | 重复提交 | 脚本会跳过已答题；在考试设置里关闭“自动切题”可减少重复 |
| 选项全部禁用 | 测试账号无答题权限 | 使用正式考试账号 |
| 程序“闪退” | 可能是正常退出 | 看 `oms_bypass.log` 末尾 `exiting with 0`；看是否有 `SERVER CLOSE cmd=6`；看 `crashes\*.dmp` |

日志位置：
- `oms_bypass.log`
- `logs\auto_exam.log`
- `logs\watch.log`
- `logs\stealth.log`
- `watch\snap_*.json` / `watch\snap_*.html`

## 6. 停止

- 关闭管理员控制台窗口，或结束 `omslauncher.exe` / `OMSClient.exe` 进程。
- 关闭绕过窗口后 Hook 失效，客户端会恢复上报。
